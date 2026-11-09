import sqlite3

conn = sqlite3.connect("storage/artifacts/group_l/asr.sqlite.bak_groupL_only")
cur = conn.cursor()
cur.execute("SELECT start_ms, end_ms, end_ms - start_ms, text_raw FROM asr_segments WHERE video_id != 'DEMO_1' LIMIT 10")
for r in cur.fetchall():
    print(f"[{r[0]}ms - {r[1]}ms | dur: {r[2]}ms]: {ascii(r[3])}")

cur.execute("SELECT avg(end_ms - start_ms), min(end_ms - start_ms), max(end_ms - start_ms) FROM asr_segments WHERE video_id != 'DEMO_1'")
stats = cur.fetchone()
print(f"\nBenchmark stats: avg={stats[0]:.0f}ms (~{stats[0]/1000:.1f}s), min={stats[1]}ms, max={stats[2]}ms")
