"""
MOD-03 (Part 2): Semi-Global Needleman-Wunsch Sequence Aligner & Miscue Post-Processor.
- Free trailing passage deletions so unattempted words when timer stops are NOT marked omitted.
- Removes pack-defined spoken fillers prior to alignment.
- Post-alignment miscue detectors: self-corrections, repetitions, contiguous line skips, and amber uncertain band.
"""

from __future__ import annotations

from typing import Any

from vaani_engine.contracts import (
    AlignedWordResult,
    InsertedWordToken,
    RecognizedWordInput,
    WordStatus,
)
from vaani_engine.linguistics import PassageToken, normalize_token, phon_distance


def align_reading(
    passage_tokens: list[PassageToken],
    recognized_words: list[RecognizedWordInput],
    pack: dict[str, Any],
    line_break_indices: list[int] | None = None,
) -> tuple[list[AlignedWordResult], list[InsertedWordToken]]:
    fillers = {normalize_token(f, pack) for f in pack["phonemes"].get("fillers", [])}
    hyp_tokens: list[tuple[RecognizedWordInput, str]] = []
    for rw in recognized_words:
        nk = normalize_token(rw.text, pack)
        if nk and nk not in fillers:
            hyp_tokens.append((rw, nk))

    n = len(passage_tokens)
    m = len(hyp_tokens)

    if n == 0:
        return [], []

    if m == 0:
        return [
            AlignedWordResult(
                idx=pt.idx,
                expected=pt.display,
                norm_key=pt.norm_key,
                heard=None,
                status_auto="unattempted",
                status_final="unattempted",
                akshara_count=len(pt.aksharas),
                aksharas=pt.aksharas,
                phon_dist=1.0,
                is_phrase_boundary=pt.is_phrase_boundary,
            )
            for pt in passage_tokens
        ], []

    # Precompute phonetic distances
    dist_matrix = [
        [phon_distance(passage_tokens[i].display, hyp_tokens[j][0].text, pack) for j in range(m)]
        for i in range(n)
    ]

    del_cost = 0.88
    ins_cost = 0.92

    dp = [[0.0] * (m + 1) for _ in range(n + 1)]
    back = [[""] * (m + 1) for _ in range(n + 1)]

    for i in range(1, n + 1):
        dp[i][0] = i * del_cost
        back[i][0] = "DEL"
    for j in range(1, m + 1):
        dp[0][j] = j * ins_cost
        back[0][j] = "INS"

    for i in range(1, n + 1):
        for j in range(1, m + 1):
            d = dist_matrix[i - 1][j - 1]
            sub_cost = 0.0 if d == 0.0 else (d * 0.85 if d <= 0.34 else 0.80)
            c_match = dp[i - 1][j - 1] + sub_cost
            c_del = dp[i - 1][j] + del_cost
            c_ins = dp[i][j - 1] + ins_cost

            best = min(c_match, c_del, c_ins)
            dp[i][j] = best
            if best == c_match:
                back[i][j] = "MATCH"
            elif best == c_del:
                back[i][j] = "DEL"
            else:
                back[i][j] = "INS"

    # Semi-global trailing gap: find row `best_i` in column `m` minimizing dp[i][m]
    # Tie-break toward higher `i` if equal cost so matched words are included
    best_i = 0
    best_score = float("inf")
    for i in range(1, n + 1):
        if dp[i][m] <= best_score + 1e-6:
            best_score = dp[i][m]
            best_i = i

    # Backtrack from (best_i, m)
    ops: list[tuple[str, int | None, int | None]] = []
    for trailing_i in range(n - 1, best_i - 1, -1):
        ops.append(("UNATTEMPTED", trailing_i, None))

    ci, cj = best_i, m
    while ci > 0 or cj > 0:
        op = back[ci][cj]
        if ci > 0 and cj > 0 and op == "MATCH":
            ops.append(("MATCH", ci - 1, cj - 1))
            ci -= 1
            cj -= 1
        elif ci > 0 and (cj == 0 or op == "DEL"):
            ops.append(("DEL", ci - 1, None))
            ci -= 1
        else:
            ops.append(("INS", None, cj - 1))
            cj -= 1

    ops.reverse()

    # Post-process insertions, repetitions, and self-corrections
    aligned_map: dict[int, AlignedWordResult] = {}
    raw_insertions: list[tuple[int, RecognizedWordInput, str]] = []
    last_passage_idx = -1

    for op, p_idx, h_idx in ops:
        if op == "UNATTEMPTED" and p_idx is not None:
            pt = passage_tokens[p_idx]
            aligned_map[p_idx] = AlignedWordResult(
                idx=pt.idx,
                expected=pt.display,
                norm_key=pt.norm_key,
                heard=None,
                status_auto="unattempted",
                status_final="unattempted",
                akshara_count=len(pt.aksharas),
                aksharas=pt.aksharas,
                phon_dist=1.0,
                is_phrase_boundary=pt.is_phrase_boundary,
            )
        elif op == "DEL" and p_idx is not None:
            pt = passage_tokens[p_idx]
            last_passage_idx = p_idx
            aligned_map[p_idx] = AlignedWordResult(
                idx=pt.idx,
                expected=pt.display,
                norm_key=pt.norm_key,
                heard=None,
                status_auto="omitted",
                status_final="omitted",
                akshara_count=len(pt.aksharas),
                aksharas=pt.aksharas,
                phon_dist=1.0,
                is_phrase_boundary=pt.is_phrase_boundary,
            )
        elif op == "MATCH" and p_idx is not None and h_idx is not None:
            pt = passage_tokens[p_idx]
            hw, _ = hyp_tokens[h_idx]
            last_passage_idx = p_idx
            d = dist_matrix[p_idx][h_idx]
            gop = hw.gop_score
            conf = hw.confidence if hw.confidence is not None else gop

            status: WordStatus
            if d == 0.0:
                if gop is not None and 0.35 <= gop <= 0.60:
                    status = "uncertain"
                else:
                    status = "correct"
            elif d <= 0.18 and (gop is None or gop >= 0.62):
                status = "correct"
            elif 0.18 < d <= 0.34 or (gop is not None and 0.35 <= gop <= 0.65):
                status = "uncertain"
            else:
                status = "substituted"

            aligned_map[p_idx] = AlignedWordResult(
                idx=pt.idx,
                expected=pt.display,
                norm_key=pt.norm_key,
                heard=hw.text,
                status_auto=status,
                status_final=status,
                akshara_count=len(pt.aksharas),
                aksharas=pt.aksharas,
                phon_dist=d,
                gop_score=gop,
                confidence=conf,
                start_ms=hw.start_ms,
                end_ms=hw.end_ms,
                is_phrase_boundary=pt.is_phrase_boundary,
            )
        elif op == "INS" and h_idx is not None:
            hw, h_norm = hyp_tokens[h_idx]
            raw_insertions.append((last_passage_idx, hw, h_norm))

    # Detect repetitions and self-corrections from extra tokens adjacent to matched words
    kept_insertions: list[InsertedWordToken] = []
    for after_idx, hw, h_norm in raw_insertions:
        next_idx = after_idx + 1
        # Repetition: extra token matches either `after_idx` or `next_idx`
        if after_idx >= 0 and after_idx in aligned_map and aligned_map[after_idx].norm_key == h_norm:
            aligned_map[after_idx].is_repetition = True
            continue
        if next_idx in aligned_map and aligned_map[next_idx].norm_key == h_norm:
            aligned_map[next_idx].is_repetition = True
            continue

        # Self-correction: partial/near attempt immediately before a genuinely correct word at `next_idx`
        if next_idx in aligned_map and aligned_map[next_idx].status_auto == "correct":
            target_norm = aligned_map[next_idx].norm_key
            partial_match = (
                len(h_norm) >= 1
                and (
                    target_norm.startswith(h_norm[: max(1, len(h_norm) - 1)])
                    or phon_distance(hw.text, aligned_map[next_idx].expected, pack) <= 0.35
                )
            )
            if partial_match:
                aligned_map[next_idx].status_auto = "self_corrected"
                aligned_map[next_idx].status_final = "self_corrected"
                aligned_map[next_idx].self_correction_attempt = hw.text
                continue

        kept_insertions.append(
            InsertedWordToken(
                after_passage_idx=after_idx,
                heard=hw.text,
                start_ms=hw.start_ms,
                end_ms=hw.end_ms,
            )
        )

    words_list = [aligned_map[i] for i in range(n)]

    # Detect contiguous line skips matching visual line spans (>= 5 contiguous omissions)
    breaks = sorted(set([-1] + (line_break_indices or []) + [n - 1]))
    for b_i in range(len(breaks) - 1):
        start_w = breaks[b_i] + 1
        end_w = breaks[b_i + 1]
        if end_w - start_w + 1 >= 5:
            span = words_list[start_w : end_w + 1]
            if all(w.status_auto == "omitted" for w in span):
                for w in span:
                    w.is_line_skip = True

    return words_list, kept_insertions
