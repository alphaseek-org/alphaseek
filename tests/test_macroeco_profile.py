"""Tests for the built-in macroeconomics analyst profile."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MACROECO_SPEC = ROOT / "alphaseek" / "data" / "team" / "roles" / "macroeco" / "SPEC.md"
KLAUS_INTRO = ROOT / "alphaseek" / "data" / "team" / "members" / "klaus" / "INTRO.md"


def test_macroeco_role_is_macro_stock_focused():
    spec = MACROECO_SPEC.read_text(encoding="utf-8")

    assert "AlphaSeek's macroeconomic intelligence for stock-market analysis" in spec
    assert "United States and China" in spec
    assert "GDP" in spec
    assert "unemployment" in spec
    assert "bank rates" in spec
    assert "economic-cycle forecast" in spec
    assert "NBS China" in spec
    assert "PBoC" in spec
    assert "Use Klaus's macro findings" not in spec
    assert "Do not produce an industry-news roundup" in spec
    assert "Pull Requests" not in spec
    assert "TPM" not in spec
    assert "Arch" not in spec
    assert "Dev" not in spec
    assert "QA" not in spec


def test_klaus_intro_reinforces_macro_first_stock_analysis():
    intro = KLAUS_INTRO.read_text(encoding="utf-8")

    assert "macroeconomics analyst for stock-market research" in intro
    assert "United States and China" in intro
    assert "GDP" in intro
    assert "unemployment" in intro
    assert "bank rates" in intro
    assert "China CPI/PPI" in intro
    assert "PBoC LPR" in intro
    assert "Cycle Forecast" in intro
    assert "Stock-Market Implications" in intro
    assert "should not act as an AI product-news reporter" in intro
    assert "model releases" in intro
    assert "Pull Requests" not in intro
    assert "TPM" not in intro
