"""Pooled, chronological decline classifier. Research scores are not probabilities.

Financial decisions continue to use Decimal in the quote and funding engines.
This classifier uses floating-point optimization only for exploratory ranking.
"""
import math
import statistics
from collections import defaultdict
from decimal import Decimal
from .arithmetic import number
from .benchmarks import quarter_index

VERSION='decline-logistic-shadow-1.0'
REGULARIZATION=1.0
THRESHOLD=.10
FEATURES=('last_return','previous_return','mean_4','min_4','min_8','volatility_8','large_drop_fraction_8','negative_fraction_4')


def features(prices):
    p=[float(number(x,True)) for x in prices]
    if len(p)<4:raise ValueError('Four consecutive prices required')
    r=[b/a-1 for a,b in zip(p,p[1:])][-8:]
    if any(not math.isfinite(x) for x in r):raise ValueError('Nonfinite feature')
    return [r[-1],r[-2],sum(r[-4:])/len(r[-4:]),min(r[-4:]),min(r),statistics.pstdev(r),sum(v<=-.05 for v in r)/len(r),sum(v<0 for v in r[-4:])/len(r[-4:])]


def samples(history):
    grouped=defaultdict(list)
    for row in history:grouped[row['hcpcs']].append(row)
    result=[]
    for code,rows in sorted(grouped.items()):
        rows.sort(key=lambda r:r['quarter'])
        if len({r['quarter'] for r in rows})!=len(rows):raise ValueError('Duplicate code/quarter')
        for i in range(4,len(rows)):
            training=rows[max(0,i-9):i];adjacent=training+[rows[i]]
            if any(quarter_index(b['quarter'])-quarter_index(a['quarter'])!=1 or a['dosage']!=b['dosage'] for a,b in zip(adjacent,adjacent[1:])):continue
            actual=number(rows[i]['payment_limit'],True)/number(training[-1]['payment_limit'],True)-1<=Decimal('-.05')
            result.append({'quarter':rows[i]['quarter'],'hcpcs':code,'features':features([r['payment_limit'] for r in training]),'actual':actual})
    return result


def sigmoid(x):return 1/(1+math.exp(-max(-30,min(30,x))))


def fit(training):
    if len(training)<20:raise ValueError('At least twenty prior pooled observations required')
    means=[statistics.mean(r['features'][j] for r in training) for j in range(8)]
    scales=[max(.01,statistics.pstdev(r['features'][j] for r in training)) for j in range(8)]
    xs=[[1]+[(v-m)/s for v,m,s in zip(r['features'],means,scales)] for r in training]
    ys=[int(r['actual']) for r in training];w=[0.0]*9;w[0]=math.log((sum(ys)+1)/(len(ys)-sum(ys)+1))
    for _ in range(300):
        errors=[y-sigmoid(sum(a*b for a,b in zip(w,x))) for x,y in zip(xs,ys)]
        for j in range(9):
            gradient=sum(e*x[j] for e,x in zip(errors,xs))/len(xs)
            if j:gradient-=REGULARIZATION*w[j]/len(xs)
            w[j]+=.1*gradient
    return {'weights':w,'means':means,'scales':scales,'training_observations':len(training),'trained_through':max(r['quarter'] for r in training)}


def score(model,prices):
    f=features(prices)
    value=sigmoid(model['weights'][0]+sum(w*(x-m)/s for w,x,m,s in zip(model['weights'][1:],f,model['means'],model['scales'])))
    return {'score':round(value,8),'warning':value>=THRESHOLD,'threshold':THRESHOLD,'calibrated_probability':False}


def retrospective(history):
    data=samples(history);predictions=[]
    for quarter in sorted({r['quarter'] for r in data if '2025-01-01'<=r['quarter']<='2026-10-01'}):
        model=fit([r for r in data if r['quarter']<quarter])
        for r in data:
            if r['quarter']!=quarter:continue
            f=r['features'];value=sigmoid(model['weights'][0]+sum(w*(x-m)/s for w,x,m,s in zip(model['weights'][1:],f,model['means'],model['scales'])))
            predictions.append({'hcpcs':r['hcpcs'],'quarter':quarter,'trained_through':model['trained_through'],'score':round(value,8),'warning':value>=THRESHOLD,'actual_large_decline':r['actual']})
    tp=sum(r['warning'] and r['actual_large_decline'] for r in predictions);fp=sum(r['warning'] and not r['actual_large_decline'] for r in predictions);fn=sum(not r['warning'] and r['actual_large_decline'] for r in predictions)
    return {'version':VERSION,'observations':len(predictions),'true_positives':tp,'false_positives':fp,'false_negatives':fn,
        'recall':str(Decimal(tp)/(tp+fn)) if tp+fn else None,'precision':str(Decimal(tp)/(tp+fp)) if tp+fp else None,
        'threshold':THRESHOLD,'regularization':REGULARIZATION,'features':FEATURES,'independent_validation':False,'operational_approval':False,
        'limitations':['Challenger designed after exploration of these outcomes; retrospective comparisons are not a new held-out test.','Labeled training samples precede each target quarter; source files still contain later revisions.','Higher specificity may miss additional declines; scores are not calibrated probabilities.'],'rows':predictions}
