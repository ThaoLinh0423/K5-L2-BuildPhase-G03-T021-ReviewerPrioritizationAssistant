from pathlib import Path
import json, collections, shutil
import argparse
parser=argparse.ArgumentParser(description='Convert group AI output to web dataset')
parser.add_argument('repo',type=Path,help='Group repository root')
parser.add_argument('--out',type=Path,default=Path(__file__).resolve().parents[1]/'data')
a=parser.parse_args(); p=a.repo/'data'; data=a.out; data.mkdir(parents=True,exist_ok=True); (data/'images').mkdir(exist_ok=True)
r=json.load(open(p/'queue/test_risk.json')); s=json.load(open(p/'queue/test_safety.json')); n=json.load(open(p/'injected/test_noisy.json')); scores={(x['image_id'],x['candidate_index']):x for x in json.load(open(p/'predictions/lightgbm/test_calibrated_scores.json'))}; c={(x['image_id'],x['candidate_index']):x for x in map(json.loads,open(p/'matching/test/candidates.jsonl'))}; safety={x['image_id']:x for x in s}; order={k:i for i,k in enumerate(n)}; pred=collections.defaultdict(list)
for x in json.load(open(p/'predictions/predictions_test_ensemble.json')):pred[x['image_id']].append(x)
assert set(n)==set(safety)=={x['image_id'] for x in r}
def label(cls,coords,confidence=None):return None if coords is None else dict(category={'bicycle':'bike','motorcycle':'motor'}.get(cls,cls),coordinates=coords,confidence=confidence)
images=[]
for x in r:
 id=x['image_id']; meta=n[id]; y=safety[id]; assert x['risk_score']==y['risk_score'] and x['safety_score']==y['safety_score']; boxes=[]
 for b in x['boxes']:
  k=(id,b['candidate_index']); a=c[k]; t=scores[k]; assert a['status']==b['status'] and t['error_probability']==b['error_probability']; assert t['impact_weight']==b['impact_weight']; li=a['label_index']; pi=a['pred_index'];
  if li is not None: assert meta['boxes'][li]['bbox']==a['label_bbox'] and meta['boxes'][li]['category_name']==a['label_class']
  if pi is not None: assert pred[id][pi]['bbox']==a['pred_bbox'] and pred[id][pi]['category_name']==a['pred_class']
  boxes.append(dict(box_id=str(b['candidate_index']),status=b['status'],error_probability=b['error_probability'],impact_weight=b['impact_weight'],original=label(a['label_class'],a['label_bbox']),predicted=label(a['pred_class'],a['pred_bbox'],a['confidence']),description=b['description']))
 images.append(dict(image_id=id,image_path='images/'+x['image_path'],width=meta['width'],height=meta['height'],original_order=order[id],risk_score=x['risk_score'],safety_score=x['safety_score'],calibrated_probability=None,metadata={k:meta[k] for k in ['weather','scene','timeofday'] }|dict(risk_rank=x['rank'],safety_rank=y['rank'],score_status=x['score_status']),boxes=boxes))
assert sum(len(x['boxes']) for x in images)==len(c)==len(scores)
json.dump(dict(schema_version='2.1-real',dataset='BDD100K',split='test',coordinate_format='xyxy_normalized',total_images=len(images),images=images),open(data/'queue.json','w'),ensure_ascii=False,separators=(',',':'))
(data/'required-images.txt').write_text('\n'.join(x['image_path'].split('/')[-1] for x in images)+'\n')
print('Verified',len(images),len(c),'candidates against original labels, predictions and calibrated box scores')
