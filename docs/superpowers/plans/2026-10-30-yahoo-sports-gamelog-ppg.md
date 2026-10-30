# Yahoo Sports Game-Log PPG Backfill Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [x]` / `- [x]`) syntax for tracking.

**Goal:** Backfill missing season/last-3 fantasy PPG from Yahoo Sports game logs using hardcoded league 55119 scoring; allow season-only form tags.

**Architecture:** Prefer agent PPG; if incomplete and `yahoo_player_id` set, fetch Sports game log, score weeks with `scoring_rules.py`, fill gaps. Season-only → `season_underperform` without `cold_last_3`.

**Tech Stack:** Python 3, httpx, beautifulsoup4, unittest.

**Spec:** `docs/superpowers/specs/2026-10-30-yahoo-sports-gamelog-ppg-design.md`  
**Branch:** `feat/yahoo-sports-gamelog-ppg`

## Global Constraints

- Hardcoded 55119 scoring (no settings scrape each run)
- Prefer agent `season_ppg`/`last3_ppg`; Sports backfill only for gaps
- Season-only: underperform ok; no invented `cold_last_3`
- No ESPN form path; commit only when user asks; keep branch after merge

---

### Task 1: Scoring rules + Sports parser

- [x] `scoring_rules.py` + unit tests (hand-calculated lines)
- [x] `yahoo_sports.py` + HTML fixture + parse tests
- [x] Pipeline: `yahoo_player_id`, season-only, backfill; pipeline tests
- [x] Docs + automation prompt; smoke dry-run

Commit only if user asks.
