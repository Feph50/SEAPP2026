import re
from typing import List, Dict, Any

def split_long_asr_segment(
    seg: Dict[str, Any],
    max_duration_ms: int = 6000,
    min_words: int = 7,
    max_words: int = 14,
) -> List[Dict[str, Any]]:
    start_ms = int(seg["start_ms"])
    end_ms = int(seg["end_ms"])
    total_dur = end_ms - start_ms
    text = str(seg.get("text_raw") or "").strip()

    if total_dur <= max_duration_ms or not text:
        return [seg]

    words = text.split()
    if len(words) <= max_words:
        return [seg]

    split_markers = {
        # English
        "and", "so", "then", "but", "because", "when", "if", "actually", "instead",
        "to", "for", "finally", "however", "although", "or", "while", "that", "which",
        # Vietnamese
        "và", "nhưng", "hoặc", "nếu", "khi", "thì", "mà", "cho", "để", "bởi", "vì",
        "tuy", "tuy_nhiên", "đồng_thời", "ngoài_ra", "do_đó", "nên"
    }

    chunks: List[str] = []
    cur_words: List[str] = []

    for w in words:
        clean_w = w.lower().strip(".,?!:;")
        cur_words.append(w)
        # Check boundary
        has_punct = bool(re.search(r"[.,?!;]", w))
        is_marker = clean_w in split_markers
        if len(cur_words) >= min_words and (has_punct or (is_marker and len(cur_words) >= min_words) or len(cur_words) >= max_words):
            chunks.append(" ".join(cur_words))
            cur_words = []

    if cur_words:
        if chunks and len(cur_words) < 4:
            # Append trailing short words to last chunk
            chunks[-1] = chunks[-1] + " " + " ".join(cur_words)
        else:
            chunks.append(" ".join(cur_words))

    if len(chunks) <= 1:
        return [seg]

    total_chars = sum(len(c) for c in chunks)
    sub_segments = []
    cur_t = start_ms

    for idx, c in enumerate(chunks):
        c = c.strip()
        if not c:
            continue
        dur = int(total_dur * (len(c) / total_chars)) if total_chars > 0 else (total_dur // len(chunks))
        # Ensure minimum duration of 1000ms
        dur = max(dur, 1000)
        e_ms = min(end_ms, cur_t + dur) if idx < len(chunks) - 1 else end_ms
        if e_ms <= cur_t:
            e_ms = cur_t + 1000

        sub_segments.append({
            "start_ms": cur_t,
            "end_ms": e_ms,
            "text_raw": c,
            "text_normalized": c.lower(),
            "text_folded": c.lower(),
        })
        cur_t = e_ms

    return sub_segments

# Test with long segment
sample_seg = {
    "start_ms": 0,
    "end_ms": 113440,
    "text_raw": "for the past two months i have been building a desk to understand what it does you need to go back on apple event nine years ago in twenty seventeenth i had just started college when apple showed his wireless charging pad your power the best part was simple put your fo on it and it would charge this idea hit right away if you have used a round wireless charger you know the phont had to be put right in the centre move it a little and will not charge sometimes i put my fo on the charger and went to sleep then i won't sacrifice i found it was still at five per cent their power would not have this problem but apple said it would not go on sail until the next year so i waited and waited and waited and waited until the ninth next year already had a job and it was still now then a certain line and guessed what apple had already castled it fin night to make out for those wasted nine years i decided to feel my own air power and mine had to be even better apple's idea was to charge your phot anywhere on upon so i wanted to build an a air power the size of a desk you would only need put your ph fault on a desk and it would charge you could even use it as a normal work desk the idea behind the air power is easy to understand this is a wireless charging coial put your foot above it and we'll charge there's enough coils to cover the whole head your fault can charge anywhere on but covering your whole desk when six hundred t coialos there will be too expensive er i mean it' be very bad for the environment actually there is small way to solve this instead of using hundreds of coils why not let one coil travel across the whole desk there is a type of wless charger to contract your phone you put your fall on a pat and a coil who moves under it charge it they only need it to bring this idea to a desk so i feel a simple round prototype the camera has above it when some one puts a fall on a desk the camera send his position to motors the motors that move the coil on a phone charge it sounds like a perfect plant that's see how it works",
}

res = split_long_asr_segment(sample_seg)
print(f"Original: 1 segment (113.4s) -> Split into {len(res)} sub-segments:")
for r in res[:10]:
    print(f"  [{r['start_ms']/1000:.1f}s - {r['end_ms']/1000:.1f}s | {(r['end_ms']-r['start_ms'])/1000:.1f}s]: {r['text_raw']}")
