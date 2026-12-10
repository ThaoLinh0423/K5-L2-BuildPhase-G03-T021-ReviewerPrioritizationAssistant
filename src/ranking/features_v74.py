"""V7.4 feature formulas from notebookbf39b5a7ae.ipynb, reconstruction cell."""
import numpy as np
EPS = 1e-9

def box(b):
    if b is None: return None
    a=np.asarray(b,dtype=float)
    return a if a.shape==(4,) and np.isfinite(a).all() and (a[2:]>a[:2]).all() else None

def geom(b):
    if b is None: return np.full(2,np.nan),np.full(2,np.nan),np.nan
    wh=b[2:]-b[:2]; return (b[:2]+b[2:])/2,wh,float(np.prod(wh))

def overlaps(a, B):
    if a is None or not len(B): return np.zeros(len(B))
    B=np.asarray(B); inter=np.maximum(0,np.minimum(a[2:],B[:,2:])-np.maximum(a[:2],B[:,:2])).prod(axis=1)
    return inter/np.maximum(EPS,geom(a)[2]+(B[:,2:]-B[:,:2]).prod(axis=1)-inter)

def numeric(x):
    try: return float(x)
    except (TypeError,ValueError): return np.nan

def stats(x):
    x=np.asarray(x,dtype=float); x=x[np.isfinite(x)]
    return [float(x.mean()),float(x.std()),float(x.min()),float(x.max())] if len(x) else [np.nan]*4

def max0(x): return float(np.max(x)) if len(x) else 0.

def minnan(x): return float(np.min(x)) if len(x) else np.nan

def side_objects(rs, side):
    unique={}
    for r in rs:
        b=box(r.get(side+'_bbox')); idx=r.get(side+'_index')
        if b is not None and idx is not None: unique[idx]=(b,r.get(side+'_class'))
    keys=list(unique); B=np.array([unique[k][0] for k in keys]).reshape(-1,4)
    cls=np.array([str(unique[k][1]) for k in keys],dtype=str)
    return np.array(keys),B,cls

def image_features(rs):
    sides={s:side_objects(rs,s) for s in ('label','pred')}
    nl,npred=map(lambda s:len(sides[s][0]),('label','pred'))
    common={'num_labels':nl,'num_preds':npred,'count_gap':npred-nl,'pred_label_ratio':(npred+1)/(nl+1),'num_candidates':len(rs)}
    for st in ('OK','MISSING','EXTRA','CLASS','LOOSE'):
        common['count_'+st.lower()]=sum(str(r.get('status')).upper()==st for r in rs)
    for key in ('confidence','iou','model_variance','num_models_agreed'):
        for stat,val in zip(('mean','std','min','max'),stats([numeric(r.get(key)) for r in rs])): common[key+'_'+stat]=val
    for r in rs:
        f=dict(common); t={}; L=box(r.get('label_bbox')); P=box(r.get('pred_bbox'))
        lc,lwh,la=geom(L); pc,pwh,pa=geom(P)
        # 26 image-wide + 24 neighbourhood + 3 pair features = 53.
        for side,other,b in [('label','pred',L),('pred','label',P)]:
            ids,B,cls=sides[side]; oi,OB,oc=sides[other]; cl=str(r.get(side+'_class')); selfmask=ids!=r.get(side+'_index'); sm=selfmask&(cls==cl)
            c,wh,area=geom(b); centers=(B[:,:2]+B[:,2:])/2; d=np.linalg.norm(centers-c,axis=1)
            iv=overlaps(b,B); cross=overlaps(b,OB); crossmask=oc==cl
            vals={'nearest_distance':minnan(d[selfmask]),'nearest_same_class_distance':minnan(d[sm]),'same_class_max_iou':max0(iv[sm]),'max_iou':max0(iv[selfmask]),'neighbors_iou03':int((iv[selfmask]>=.3).sum()),'neighbors_iou05':int((iv[selfmask]>=.5).sum()),'same_class_count':int((cls==cl).sum()),'best_cross_iou':max0(cross),'best_same_cross_iou':max0(cross[crossmask]),'cross_count03':int((cross>=.3).sum()),'area':area,'center_boundary':minnan(np.r_[c,1-c])}
            f.update({side+'_'+k:v for k,v in vals.items()})
            altmask=oi!=r.get(other+'_index'); alt=cross[altmask]; alt_same=cross[altmask&crossmask]; current=numeric(r.get('iou')); current=current if np.isfinite(current) else 0.
            vv={'alt_iou':max0(alt),'alt_same_class_iou':max0(alt_same),'alt_gain':max0(alt)-current,'matching_margin':current-max0(alt),'match_rank':1+int((alt>current).sum()),'competitors03':int((alt>=.3).sum()),'competitors05':int((alt>=.5).sum()),'nearest_cross_distance':minnan(np.linalg.norm((OB[:,:2]+OB[:,2:])/2-c,axis=1)),'nearest_same_class_distance':minnan(np.linalg.norm((OB[crossmask,:2]+OB[crossmask,2:])/2-c,axis=1))}
            t.update({side+'_'+k:v for k,v in vv.items()})
        f.update(center_distance_relative=float(np.linalg.norm(pc-lc)/max(EPS,np.sqrt(la))) if L is not None and P is not None else np.nan,area_ratio=pa/max(EPS,la) if L is not None and P is not None else np.nan,aspect_ratio_delta=float(np.log((pwh[0]/pwh[1])/(lwh[0]/lwh[1]))) if L is not None and P is not None else np.nan)
        names=['ioa_label','ioa_pred','signed_log_area_ratio','signed_log_width_ratio','signed_log_height_ratio','signed_log_aspect_ratio','center_dx','center_dy','left_edge_delta','right_edge_delta','top_edge_delta','bottom_edge_delta','horizontal_asymmetry','vertical_asymmetry','edge_error_mean','edge_error_max','scale_change','translation_change','label_containment','pred_containment']
        vals=[np.nan]*20
        if L is not None and P is not None:
            inter=float(np.maximum(0,np.minimum(L[2:],P[2:])-np.maximum(L[:2],P[:2])).prod()); d=(P-L)/np.r_[lwh,lwh]; shift=(pc-lc)/lwh; logs=np.log(pwh/lwh)
            vals=[inter/la,inter/pa,np.log(pa/la),*logs,logs[0]-logs[1],*shift,d[0],d[2],d[1],d[3],abs(d[0]+d[2]),abs(d[1]+d[3]),np.abs(d).mean(),np.abs(d).max(),np.linalg.norm(logs),np.linalg.norm(shift),float(inter/la>=.99),float(inter/pa>=.99)]
        t.update(zip(names,vals))
        assert len(f)==53 and len(t)==38,(len(f),len(t))
        yield {'image_id':r['image_id'],'candidate_index':r['candidate_index'],**{'v63_'+k:v for k,v in f.items()},**{'v66_'+k:v for k,v in t.items()}}

def normalize(v): return str(v).strip().lower() if v is not None and str(v).strip() else 'undefined'
