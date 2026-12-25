"""Daily order-up-to simulation. One distribution centre, six product lines."""
from pathlib import Path
from math import sqrt, ceil
import numpy as np
import pandas as pd
from report import sql, publish, view, row, card

HERE = Path(__file__).resolve().parent
FLOOR = .97


def simulate():
    rng = np.random.default_rng(702)
    history=[]
    for sku,mean,lead,cost in [('Tea',36,2,6),('Coffee',22,4,16),('Oats',29,3,7),
                               ('Rice',40,3,9),('Soap',18,5,4),('Cocoa',12,6,11)]:
        for d in range(280):
            rate=mean*(1.32 if d%7 in (5,6) else 1)*rng.lognormal(-.02,.20)
            history.append((sku,d,rng.poisson(rate),lead,cost))
    return pd.DataFrame(history,columns=['sku','day','demand','lead','cost'])


def replay(data,z,stress=False):
    stock, due, rows=0,{},[]
    for r in data.itertuples():
        received=due.pop(r.day,0)
        stock+=received
        # Order in cartons of six. Deliveries arrive before the day's sales.
        horizon=r.lead+1
        safety=z*sqrt(max(0,r.second_moment-r.forecast**2)*horizon)
        target=ceil(r.forecast*horizon+safety)
        order=6*max(0,ceil((target-stock-sum(due.values()))/6))
        if order:
            # An unannounced supplier disruption affects one in five order dates.
            arrival=r.day+r.lead+(2 if stress and r.day%5==0 else 0)
            due[arrival]=due.get(arrival,0)+order
        sold=min(stock,r.demand)
        stock-=sold
        lost=r.demand-sold
        assert stock>=0 and order%6==0
        rows.append((r.sku,r.day,received,order,r.demand,sold,lost,stock,
                     stock*r.cost*.22/365, lost*r.cost*.35, 3.0 if order else 0.0))
    result=pd.DataFrame(rows,columns=['sku','day','received','ordered','demand','sold',
                                          'lost','stock','holding','missed','ordering'])
    assert result.received.sum()==stock+result.sold.sum()
    assert result.ordered.sum()==result.received.sum()+sum(due.values())
    return result


def compare(log):
    a=log.groupby('sku',as_index=False).agg(
        demand=('demand','sum'),filled=('sold','sum'),missed_units=('lost','sum'),
        mean_stock=('stock','mean'),holding=('holding','sum'),lost_margin=('missed','sum'),
        ordering=('ordering','sum'))
    a['fill']=a.filled/a.demand
    a['cost']=a.holding+a.lost_margin+a.ordering
    assert (a.demand == a.filled+a.missed_units).all()
    return a


def main():
    hist=simulate()
    plan=sql(HERE,history=hist).query('observations==28')
    for sku, group in hist.groupby('sku'):
        first=plan[plan.sku==sku].iloc[0]
        assert first.day==28 and np.isclose(first.forecast,group.demand.iloc[:28].mean())
    levels=[i/2 for i in range(10)]
    def run(z,first,last,stress=False):
        # Same 28 day warm-up for each policy, excluded from scoring.
        data=plan[plan.day.between(first-28,last)]
        flow=pd.concat([replay(g,z,stress) for _,g in data.groupby('sku')])
        return compare(flow[flow.day>=first])
    scores=[]
    for z in levels:
        a=run(z,56,167)
        scores.append(dict(buffer=z,fill=a.filled.sum()/a.demand.sum(),cost=a.cost.sum()))
    grid=pd.DataFrame(scores)
    feasible=grid[grid.fill>=FLOOR]
    assert len(feasible)>0
    best=float(feasible.loc[feasible.cost.idxmin(),'buffer'])
    best_two=feasible.nsmallest(2,'cost')
    gap=best_two.cost.iloc[1]-best_two.cost.iloc[0]
    frames=[]
    delays=[]
    for z in levels:
        a=run(z,168,279)
        late=run(z,168,279,stress=True)
        assert (late.demand==a.demand).all()
        delays.append(dict(buffer=f'{z:.1f}x',standard_fill=a.filled.sum()/a.demand.sum(),
                           delayed_fill=late.filled.sum()/late.demand.sum(),standard_cost=a.cost.sum(),
                           delayed_cost=late.cost.sum(),missed=late.missed_units.sum()))
        a['buffer']=f'{z:.1f}x'
        frames.append(a)
    out=pd.concat(frames)
    base=frames[0]
    views=[]
    for z in [best]+[k for k in levels if k!=best]:
        a=frames[levels.index(z)]
        assert (a.demand==base.demand).all()
        fill=a.filled.sum()/a.demand.sum()
        views.append(view(f'{z:.1f}x', 'Demand filled by product',
            [row(r.sku,r.fill*100,'%') for r in a.itertuples()],
            [card('Unit fill',f'{fill:.2%}'),card('Missed units',f'{a.missed_units.sum():,}'),
             card('Policy cost',f'${a.cost.sum():,.0f}'),card('Cost vs zero (NZD)',f'{a.cost.sum()-base.cost.sum():+,.0f}')],
            f"The {z:.1f}x buffer {'meets' if fill>=FLOOR else 'misses'} the 97% overall fill target in the final 112 days. Compare missed margin with carrying and order costs. Check {a.loc[a.fill.idxmin(),'sku']} first for availability.",
            ['Product','Demand','Lost units','Avg stock','Policy cost'],
            [[r.sku,r.demand,r.missed_units,f'{r.mean_stock:.1f}',f'${r.cost:,.0f}'] for r in a.itertuples()],
            'The cost includes lost margin, ordering and holding. It excludes the normal purchase cost of units sold.'))
    stress=pd.DataFrame(delays)
    first,second=[delays[levels.index(z)] for z in best_two.buffer]
    publish(HERE,views,out,{'policy_selection':grid,'supplier_delay':stress},f'{best:.1f}x safety buffer',
        'How much stock protects service at the lowest cost?',
        f"The two best policies were NZ${gap:.2f} apart in validation. With supplier delays, {first['buffer']} filled {first['delayed_fill']:.1%} of demand and {second['buffer']} filled {second['delayed_fill']:.1%}. Check the cost before choosing.",
        ['Generated 280 days of uncensored demand for six products. SQL uses the preceding 28 days for the forecast and population variance. Each morning receive orders, review inventory including open orders, then fulfil demand.',
         'Target units = mean daily demand times (lead days + 1) plus the buffer multiplier times daily standard deviation times the square root of (lead days + 1). Round orders up to six units. Unserved demand is lost.',
         'Days 57 to 168 select one of ten multipliers. Days 169 to 280 compare it with zero buffer on identical demand. Both periods start after a separate 28 day inventory warm up. Annual holding rate 22%, NZ$3 per order, lost contribution 35% of unit cost.',
         'Stress scenario: without warning, orders on every fifth calendar date (starting day 1) take two extra days, including during warm up. Demand and forecast rules do not change. This is a scenario, not an estimate of actual delays. No expiry or capacity limits.'],
        'sku','buffer',['missed_units','cost','holding','lost_margin'])


if __name__ == '__main__':
    main()
