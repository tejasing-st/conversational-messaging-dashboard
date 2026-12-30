"""Cost and budget guards for every AI call (spec 3 research R7, R8; FR-221, FR-222).

Before each call a worst-case cost is reserved under a lock. The call is refused when judge
spend plus open judge reservations would pass the judge limit ($15, judge calls only), or when
all logged spend plus AI_SPEND_OFFSET_USD plus open reservations would pass the project cap
($250). After the call the reservation is replaced by the actual cost in the cost log.
"""

import asyncio
from dataclasses import dataclass

from ai.model_client import ModelUsage
from ai.store import CostRow, Store

# US dollars per million tokens: (input, output). Source: Anthropic pricing, Dec 2026.
PRICES: dict[str, tuple[float, float]] = {
    "claude-sonnet-5-6": (2.0, 10.0),
    "claude-sonnet-5-5": (2.0, 10.0),
    "claude-sonnet-5": (2.0, 10.0),
    "claude-opus-5-6": (4.0, 20.0),
    "claude-opus-5-5": (4.0, 20.0),
    "claude-opus-4-8": (5.0, 25.0),
    "claude-haiku-5-5": (0.10, 0.50),
}
# A model missing from the table (for example a fallback model) is priced at the highest listed
# rate so spend is never under-counted.
UNKNOWN_PRICE = (max(p[0] for p in PRICES.values()), max(p[1] for p in PRICES.values()))
CHARS_PER_TOKEN = 4
SAFETY_MARGIN = 1.3


def cost_usd(model: str, input_tokens: int, output_tokens: int) -> float:
    """Cost of a call from its token usage and the price table."""
    price_in, price_out = PRICES.get(model, UNKNOWN_PRICE)
    return (input_tokens * price_in + output_tokens * price_out) / 1_000_000


def estimate_cost(model: str, text: str, max_tokens: int) -> float:
    """Worst-case cost: input estimated from text length × 1.3, plus max_tokens of output."""
    price_in, price_out = PRICES.get(model, UNKNOWN_PRICE)
    input_tokens = len(text) / CHARS_PER_TOKEN * SAFETY_MARGIN
    return (input_tokens * price_in + max_tokens * price_out) / 1_000_000


@dataclass(frozen=True)
class CallQuality:
    """What is logged about a call besides its cost (constitution IX)."""

    prompt_version: str | None = None
    latency_ms: int | None = None
    stop_reason: str | None = None


class LimitReached(Exception):
    """Raised when a call would pass the judge limit ("judge") or the project cap ("cap")."""

    def __init__(self, kind: str) -> None:
        """Create the error.

        Args:
            kind: "judge" or "cap".
        """
        super().__init__(kind)
        self.kind = kind


@dataclass
class Reservation:
    """Money held for one call until its real cost is known."""

    purpose: str
    amount: float


class Budget:
    """Holds reservations and checks the limits against the cost log."""

    def __init__(self, store: Store, judge_limit: float, project_cap: float, offset: float) -> None:
        """Create the budget.

        Args:
            store: Where logged spend is read from and written to.
            judge_limit: Total judge spend allowed across all runs.
            project_cap: Total AI spend allowed, counting the offset.
            offset: AI spend outside the app (AI_SPEND_OFFSET_USD).
        """
        self.store = store
        self.judge_limit = judge_limit
        self.project_cap = project_cap
        self.offset = offset
        self._open: list[Reservation] = []
        self._lock = asyncio.Lock()

    @property
    def reserved_usd(self) -> float:
        """Money held by open reservations."""
        return sum(r.amount for r in self._open)

    def judge_limit_reached(self) -> bool:
        """True when logged judge spend has reached the judge limit."""
        return self.store.spend("judge") >= self.judge_limit

    def cap_reached(self) -> bool:
        """True when logged spend plus the offset has reached the project cap."""
        return self.store.spend() + self.offset >= self.project_cap

    async def reserve(self, purpose: str, amount: float) -> Reservation:
        """Hold money for a call, or refuse it.

        Args:
            purpose: "judge" or "rewrite".
            amount: Worst-case cost of the call.

        Returns:
            The reservation.

        Raises:
            LimitReached: If the call would pass the judge limit or the project cap.
        """
        async with self._lock:
            held = self.reserved_usd
            if self.store.spend() + self.offset + held + amount > self.project_cap:
                raise LimitReached("cap")
            if purpose == "judge":
                held_judge = sum(r.amount for r in self._open if r.purpose == "judge")
                if self.store.spend("judge") + held_judge + amount > self.judge_limit:
                    raise LimitReached("judge")
            reservation = Reservation(purpose, amount)
            self._open.append(reservation)
            return reservation

    async def release(self, reservation: Reservation) -> None:
        """Drop a reservation when no call was made."""
        async with self._lock:
            if reservation in self._open:
                self._open.remove(reservation)

    async def record(self, reservation: Reservation, model: str, input_tokens: int,
                     output_tokens: int, call_id: str | None = None,
                     quality: CallQuality | None = None) -> CostRow:
        """Log a finished call and replace its reservation by the actual cost.

        Returns:
            The cost log row.
        """
        q = quality or CallQuality()
        async with self._lock:
            row = self.store.add_cost(model, reservation.purpose, input_tokens, output_tokens,
                                      cost_usd(model, input_tokens, output_tokens), call_id,
                                      prompt_version=q.prompt_version, latency_ms=q.latency_ms,
                                      stop_reason=q.stop_reason)
            if reservation in self._open:
                self._open.remove(reservation)
            return row

    async def record_usage(self, reservation: Reservation, usage: list[ModelUsage],
                           call_id: str | None = None,
                           quality: CallQuality | None = None) -> float:
        """Log every usage part of one request and settle its reservation.

        The first part replaces the reservation; later parts (a server-side fallback model)
        are logged as extra rows with their own model's price. With no usage the reservation is
        released.

        Args:
            reservation: The money held for the request.
            usage: Usage by model, in the order the API reported it.
            call_id: The call the request was about, if any.
            quality: Prompt version, latency and stop reason, logged on every part.

        Returns:
            The request's total cost in US dollars.
        """
        q = quality or CallQuality()
        total = 0.0
        for index, part in enumerate(usage):
            if index == 0:
                await self.record(reservation, part.model, part.input_tokens,
                                  part.output_tokens, call_id=call_id, quality=q)
            else:
                self.store.add_cost(part.model, reservation.purpose, part.input_tokens,
                                    part.output_tokens,
                                    cost_usd(part.model, part.input_tokens, part.output_tokens),
                                    call_id, prompt_version=q.prompt_version,
                                    latency_ms=q.latency_ms, stop_reason=q.stop_reason)
            total += cost_usd(part.model, part.input_tokens, part.output_tokens)
        if not usage:
            await self.release(reservation)
        return total
