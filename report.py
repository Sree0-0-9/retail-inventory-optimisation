"""Run the SQL in memory, then export non-identifying data and a portable report."""
import json
import sqlite3
from contextlib import closing
from pathlib import Path
import numpy as np
import pandas as pd


def sql(root, extra=None, **inputs):
    with closing(sqlite3.connect(':memory:')) as db:
        for name, frame in inputs.items():
            frame.to_sql(name, db, index=False)
        query = (root/'analysis.sql').read_text(encoding='utf8').strip().rstrip(';')
        if extra:
            prefix, final = query.rsplit(';', 1)
            db.executescript(prefix+';')
            return pd.read_sql_query(final,db),pd.read_sql_query(extra,db)
        return pd.read_sql_query(query, db)


def row(name, amount, unit=''):
    return [name,round(float(amount),2),unit]


def card(name, value):
    return [name,str(value)]


def view(label, chart, bars, cards, finding, headers, rows, note):
    assert len(cards)==4 and len(rows)>0 and all(len(r)==len(headers) for r in rows)
    return dict(label=label, chart=chart, bars=bars, cards=cards, finding=finding,
                headers=headers, rows=rows, note=note)


def publish(root, views, summary, extra, headline, question, decision, method, axis, split, metrics):
    if 'inactive' in metrics:
        summary['inactive']=summary.starters-summary.active
    info=json.loads((root/'case.json').read_text(encoding='utf8'))
    doc=dict(**info,headline=headline,question=question,decision=decision,method=method,
             views=views,axis=axis,split=split,metrics=metrics)
    out=root/'results'
    out.mkdir(exist_ok=True)
    assert len(set(v['label'] for v in views))==len(views)
    assert all(k in summary for k in [axis,split]+metrics)
    assert not summary.duplicated([axis,split]).any()
    for name,frame in dict(summary=summary,**extra).items():
        assert not frame.empty and not frame.isna().any().any(), name
        assert np.isfinite(frame.select_dtypes(include='number')).all().all(), name
        frame.to_csv(out/(name+'.csv'),index=False,float_format='%.9f',lineterminator='\n')
    raw=json.dumps(doc,allow_nan=False,indent=2,default=lambda x:x.item())
    (out/'analysis.json').write_text(raw,encoding='utf8')
    print(info['title'],headline,views[0]['cards'],views[0]['finding'])
    if (root/'dashboard.template').is_file():
        from render import render
        render(root)
