"""
Property-based tests for LLMService token limit enforcement.

**Validates: Requirements 6.12**

Requirement 6.12: THE LLM_Service SHALL limit input to 50,000 tokens and
summarize if content exceeds limit.

Property 6: Token Limit Enforcement
    6a — Output always fits within budget when input exceeds it.
    6b — Short inputs (already within budget) are returned unchanged.
    6c — Truncation is monotone: a tighter budget yields ≤ tokens than a looser one.
    6d — Proportional allocation: larger source gets allocated more tokens than
         a smaller source when truncation is forced.
"""

from __future__ import annotations

from hypothesis import given, settings
from hypothesis import strategies as st

from app.services.llm_service import _summarize_content, _count_tokens, MAX_INPUT_TOKENS


# ---------------------------------------------------------------------------
# Strategies
# ---------------------------------------------------------------------------

# A realistic alphabet to keep token counts predictable (all ASCII words).
_text = st.text(
    alphabet=st.characters(whitelist_categories=("Ll", "Lu", "Nd"), whitelist_characters=" "),
    min_size=0,
    max_size=5_000,
)

# A dict of 1–5 sources with moderately long values.
_content_dict = st.dictionaries(
    keys=st.text(alphabet="abcdefghijklmnopqrstuvwxyz_", min_size=1, max_size=20),
    values=_text,
    min_size=1,
    max_size=5,
)

# A dict whose total tokens are guaranteed to stay under MAX_INPUT_TOKENS.
# We generate each value as ≤ 500 characters (~125 tokens); with ≤ 5 sources
# that tops out around 625 tokens, well under 50 000.
_small_content_dict = st.dictionaries(
    keys=st.text(alphabet="abcdefghijklmnopqrstuvwxyz_", min_size=1, max_size=20),
    values=st.text(
        alphabet=st.characters(whitelist_categories=("Ll", "Lu", "Nd"), whitelist_characters=" "),
        min_size=0,
        max_size=500,
    ),
    min_size=1,
    max_size=5,
)

# Budget values in a range that is meaningful for over-budget testing.
_budget = st.integers(min_value=200, max_value=MAX_INPUT_TOKENS)


# ---------------------------------------------------------------------------
# Property 6a — Output always fits within budget
# ---------------------------------------------------------------------------

@settings(max_examples=100)
@given(raw_content=_content_dict)
def test_output_fits_within_budget(raw_content: dict[str, str]) -> None:
    """
    Property 6a: _summarize_content with budget=MAX_INPUT_TOKENS never
    produces an output whose total token count exceeds the budget.

    **Validates: Requirements 6.12**
    """
    budget = MAX_INPUT_TOKENS
    result = _summarize_content(raw_content, budget)

    total_in = sum(_count_tokens(v) for v in raw_content.values() if v)
    total_out = sum(_count_tokens(v) for v in result.values() if v)

    if total_in > budget:
        assert total_out <= budget, (
            f"Output token count {total_out} exceeds budget {budget}. "
            f"Input token count was {total_in}."
        )
    else:
        # Already within budget — output must equal input
        assert result == raw_content


# ---------------------------------------------------------------------------
# Property 6b — Short inputs are never truncated
# ---------------------------------------------------------------------------

@settings(max_examples=100)
@given(raw_content=_small_content_dict)
def test_short_input_is_not_modified(raw_content: dict[str, str]) -> None:
    """
    Property 6b: When total tokens of raw_content ≤ budget, _summarize_content
    returns the dict unchanged (no values modified).

    **Validates: Requirements 6.12**
    """
    budget = MAX_INPUT_TOKENS
    total_tokens = sum(_count_tokens(v) for v in raw_content.values() if v)

    # Confirm strategy actually produced a within-budget input.
    assert total_tokens <= budget, (
        f"Strategy produced an over-budget input ({total_tokens} tokens); "
        "adjust max_size in the strategy."
    )

    result = _summarize_content(raw_content, budget)
    assert result == raw_content, (
        f"Short input was unexpectedly modified. "
        f"total_tokens={total_tokens}, budget={budget}."
    )


# ---------------------------------------------------------------------------
# Property 6c — Truncation is monotone with budget
# ---------------------------------------------------------------------------

@settings(max_examples=100)
@given(
    raw_content=_content_dict,
    b1=st.integers(min_value=200, max_value=MAX_INPUT_TOKENS - 1),
    delta=st.integers(min_value=1, max_value=5_000),
)
def test_monotone_truncation(
    raw_content: dict[str, str],
    b1: int,
    delta: int,
) -> None:
    """
    Property 6c: For the same raw_content, using a tighter budget b1 never
    yields more total tokens than a looser budget b2 = b1 + delta.

    total_tokens(_summarize_content(content, b1)) ≤
    total_tokens(_summarize_content(content, b2))

    **Validates: Requirements 6.12**
    """
    b2 = b1 + delta

    out1 = _summarize_content(raw_content, b1)
    out2 = _summarize_content(raw_content, b2)

    tokens1 = sum(_count_tokens(v) for v in out1.values() if v)
    tokens2 = sum(_count_tokens(v) for v in out2.values() if v)

    assert tokens1 <= tokens2, (
        f"Monotone property violated: b1={b1} gave {tokens1} tokens, "
        f"b2={b2} gave {tokens2} tokens (expected tokens1 ≤ tokens2)."
    )


# ---------------------------------------------------------------------------
# Property 6d — Proportional allocation is respected
# ---------------------------------------------------------------------------

@settings(max_examples=100)
@given(
    small_size=st.integers(min_value=100, max_value=500),
    large_multiplier=st.integers(min_value=3, max_value=10),
    filler=st.text(
        alphabet="abcdefghijklmnopqrstuvwxyz ",
        min_size=1,
        max_size=1,
    ),
)
def test_proportional_allocation(
    small_size: int,
    large_multiplier: int,
    filler: str,
) -> None:
    """
    Property 6d: When two sources have different sizes and the budget forces
    truncation, the larger source is allocated at least as many tokens as the
    smaller source (proportional fairness).

    **Validates: Requirements 6.12**
    """
    small_text = filler * small_size
    large_text = filler * (small_size * large_multiplier)

    small_tokens = _count_tokens(small_text)
    large_tokens = _count_tokens(large_text)

    total = small_tokens + large_tokens

    # Choose a budget that forces overall truncation but is generous enough
    # for both sources to receive at least the 200-token floor.
    budget = max(500, int(total * 0.5))

    # Only test when total actually exceeds the budget (truncation is needed).
    if total <= budget:
        return

    raw_content = {"small_source": small_text, "large_source": large_text}
    result = _summarize_content(raw_content, budget)

    allocated_small = _count_tokens(result["small_source"])
    allocated_large = _count_tokens(result["large_source"])

    assert allocated_large >= allocated_small, (
        f"Proportional fairness violated: large source got {allocated_large} tokens "
        f"but small source got {allocated_small} tokens. "
        f"Input sizes: small={small_tokens}, large={large_tokens}, budget={budget}."
    )
