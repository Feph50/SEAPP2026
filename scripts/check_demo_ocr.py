from pymilvus import connections, Collection

connections.connect(host='127.0.0.1', port=19530)
col = Collection('seapp_video_moments')
res = col.query(expr="video_id == 'DEMO_1'", output_fields=['keyframe_id', 'timestamp_ms', 'ocr_text'], limit=1000)
has_ocr = [r for r in res if r.get('ocr_text', '').strip()]
print('Total DEMO_1 in Milvus:', len(res), 'With OCR:', len(has_ocr))
for r in has_ocr[:15]:
    txt = r['ocr_text'].split('\n')[0]
    print(f"  [{r['timestamp_ms']/1000:.1f}s]: {txt}")
