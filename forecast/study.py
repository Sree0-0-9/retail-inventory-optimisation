"""Rolling origin comparison on the parent study's exact demand and policies."""
import sqlite3
import sys
from pathlib import Path
from contextlib import closing

import numpy as np
import pandas as pd
import statsmodels.api as sm

HOME = Path(__file__).resolve().parent
sys.path.insert(0, str(HOME.parent))
from build import simulate, sql, replay, FLOOR

METHODS = ['28 day mean', 'Last week', 'Weekday OLS']


def predictions(prior, horizon):
    # Day zero starts week one. Refit using at most twelve completed weeks.
    n = len(prior)
    start = max(0, n - 84)
    weekday = np.eye(7)
    fit = sm.OLS(prior[start:n], weekday[np.arange(start, n) % 7]).fit()
    days = np.arange(n, n + horizon)
    return [np.full(horizon, prior[-28:].mean()), prior[days-7],
            fit.predict(weekday[days % 7])]


def make_plan():
    data = simulate()
    plan = sql(HOME.parent, history=data).query('observations == 28').copy()
    rows = []
    for sku, item in data.groupby('sku'):
        values = item.demand.to_numpy()
        horizon = int(item.lead.iloc[0]) + 1
        for d in range(28, len(values)):
            pred = predictions(values[:d], horizon)
            for name, p in zip(METHODS, pred):
                rows.append([sku, d, name, p[0], p.mean()])
    fc = pd.DataFrame(rows, columns=['sku','day','method','estimate','daily_equivalent'])
    joint = fc.merge(plan, on=['sku','day'], validate='many_to_one')
    ref = joint.method == METHODS[0]
    assert np.allclose(joint.loc[ref,'estimate'], joint.loc[ref,'forecast'])
    # The parent simulator takes a daily mean. Preserve its trailing variance.
    variance = joint.second_moment - joint.forecast ** 2
    joint['forecast'] = joint.daily_equivalent
    joint['second_moment'] = joint.forecast ** 2 + variance
    assert len(joint) == 6*252*3
    return joint


def metrics(df):
    return df.assign(mae=df.absolute_error/df.n, rmse=np.sqrt(df.squared_error/df.n),
                     wape=df.absolute_error/df.units, bias=df.net_error/df.n,
                     fill=df.filled/df.units, cost=df.holding+df.lost_margin+df.ordering)


def evaluate(plan, start, delay=False):
    # Same 28-day warm up and 3x safety factor: only the forecast changes.
    logs = []
    for (method, sku), part in plan[plan.day.between(start-28, start+111)].groupby(['method','sku']):
        g = part.sort_values('day')
        runs = replay(g, 3.0, delay)
        runs['method'] = method
        runs['estimate'] = g.estimate.to_numpy()
        logs.append(runs)
    logs = pd.concat(logs,ignore_index=True)
    with closing(sqlite3.connect(':memory:')) as db:
        logs.to_sql('trial',db,index=False)
        bysku = pd.read_sql_query((HOME/'analysis.sql').read_text(),db,params={'start':start,'end':start+111})
    assert (bysku.n==112).all() and (bysku.filled+bysku.lost==bysku.units).all()
    total = bysku.groupby('method',as_index=False).sum(numeric_only=True)
    assert total.units.nunique()==1
    return metrics(total),metrics(bysku),logs[logs.day>=start].copy()


def main():
    out=HOME/'results'
    out.mkdir(exist_ok=True)
    plan=make_plan()
    valid,_,_=evaluate(plan,56)
    choice=valid[valid.fill>=FLOOR].sort_values(['wape','cost']).iloc[0].method
    test,detail,daily=evaluate(plan,168)
    delayed,_,_=evaluate(plan,168,True)
    parent=pd.read_csv(HOME.parent/'results/summary.csv')
    ref=parent[parent.buffer=='3.0x'].sort_values('sku')
    assert np.allclose(ref.cost,detail[detail.method==METHODS[0]].cost)
    assert np.allclose(ref.fill,detail[detail.method==METHODS[0]].fill)
    test['selected']=(test.method==choice).astype(int)
    daily['week']=(daily.day-168)//7+1
    daily['day']+=1
    weekly=daily.groupby(['week','sku','method'],as_index=False)[['demand','estimate']].sum()
    for key,df in dict(validation=valid,summary=detail,comparison=test,
                       supplier_delay=delayed,daily=daily,weekly=weekly).items():
        assert np.isfinite(df.select_dtypes('number')).all().all()
        df.to_csv(out/(key+'.csv'),index=False,float_format='%.10f',lineterminator='\n')
    print(choice, test[['method','mae','rmse','wape','fill','cost','holding','lost_margin','ordering','lost']].to_string(index=False))
    print(delayed[['method','cost','fill']])
    from display import create
    create(HOME, 'inventory')


if __name__=='__main__':
    main()
