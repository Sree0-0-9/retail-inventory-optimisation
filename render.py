"""Build the offline dashboard and portable Power BI source from the same run."""
import base64
import csv
import json
import zlib
from pathlib import Path

base='https://developer.microsoft.com/json-schemas/fabric/'
def save(folder,name,schema,/,**payload):
    folder.mkdir(parents=True,exist_ok=True)
    data={'$schema':base+schema+'/schema.json',**payload} if schema else payload
    (folder/name).write_text(json.dumps(data,indent=2)+'\n')
money='"$"#,##0;("$"#,##0);"-"'
rate='0.00%;(0.00%);0.00%'
count='#,##0'
def powerbi(res,d):
    source='results/summary.csv'
    axis,split=d['axis'],d['split']
    table='Study'
    title=d['title']
    with (res/source).open(encoding='utf8') as file:
        cols=next(csv.reader(file))
    types=['s' if c in (axis,split,'sensitivity') else 'd' for c in cols]
    measures={}
    for field in d['metrics']:
        name,fmt=LABELS[field]
        expr=total(field)
        if field in RATIOS:
            num,den=RATIOS[field]
            expr=f'DIVIDE({total(num)}, {total(den)})'
        if field in ('price','recall'):
            expr=f"SELECTEDVALUE('Study'[{field}])"
        # Do not sum mutually exclusive policies, repeated cohorts or funnel stages.
        restrict={'01':[axis,split], '03':[split], '04':[axis], '05':[split], '06':[split]}.get(d['number'],[])
        if restrict:
            guard=' && '.join(f"HASONEVALUE('Study'[{c}])" for c in restrict)
            expr=f'IF({guard}, {expr})'
        measures[name]=(expr,fmt)
    charts=[('clusteredBarChart',axis,[m]) for m in list(measures)[:3]]
    charts.append(('tableEx',axis,[split]+list(measures)))
    dest=res/'PowerBI'
    dest.mkdir(exist_ok=True)
    report=dest/(table+'.Report');model=dest/(table+'.SemanticModel')
    definition=report/'definition';pid='ae837aa11f06a66a09'+d['number']
    save(dest,table+'.pbip','pbip/pbipProperties/1.0.0',version='1.0',artifacts=[{'report':{'path':report.name}}],settings={'enableAutoRecovery':True})
    save(report,'definition.pbir','item/report/definitionProperties/2.0.0',version='4.0',datasetReference={'byPath':{'path':'../'+model.name}})
    save(model,'definition.pbism','item/semanticModel/definitionProperties/1.0.0',version='1.0',settings={})
    save(definition,'version.json','item/report/definition/versionMetadata/1.0.0',version='2.0.0')
    save(definition,'report.json','item/report/definition/report/2.0.0',themeCollection={})
    save(definition/'pages','pages.json','item/report/definition/pagesMetadata/1.0.0',pageOrder=[pid],activePageName=pid)
    page=definition/'pages'/pid
    save(page,'page.json','item/report/definition/page/2.0.0',name=pid,displayName=title,displayOption='FitToPage',height=720,width=1280)
    raw=(res/source).read_bytes()
    cols=raw.decode().splitlines()[0].split(',')
    assert len(cols)==len(types)
    data=base64.b64encode(zlib.compress(raw)[2:-4]).decode()
    mtype={'s':'type text','i':'Int64.Type','d':'type number'}
    cast=', '.join('{"'+c+'", '+mtype[t]+'}' for c,t in zip(cols,types))
    query=['let','    Raw = Binary.Decompress(Binary.FromText("'+data+'", BinaryEncoding.Base64), Compression.Deflate),','    Rows = Csv.Document(Raw, [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),','    Headers = Table.PromoteHeaders(Rows, [PromoteAllScalars=true]),','    Typed = Table.TransformColumnTypes(Headers, {'+cast+'}, "en-NZ")','in','    Typed']
    external=query.copy();external[1]='    Raw = File.Contents(SourcePath),'
    (dest/'Refresh-from-CSV.pq').write_text('\n'.join(external))
    columns=[{'name':c,'dataType':{'s':'string','i':'int64','d':'double'}[t],'sourceColumn':c,'summarizeBy':'none'} for c,t in zip(cols,types)]
    calc=[{'name':key,'expression':expr,'formatString':num} for key,(expr,num) in measures.items()]
    tab={'name':table,'columns':columns,'measures':calc,'partitions':[{'name':table,'mode':'import','source':{'type':'m','expression':query}}]}
    save(model,'model.bim',None,compatibilityLevel=1601,model={'culture':'en-NZ','defaultPowerBIDataSourceVersion':'powerBI_V3','sourceQueryCulture':'en-NZ','tables':[tab]})
    lines=['DEFINE']+[f"    MEASURE 'Study'[{k}] = {ex}" for k,(ex,_) in measures.items()]
    lines+=['EVALUATE',f"SUMMARIZECOLUMNS('Study'[{axis}], 'Study'[{split}],"]
    lines.append(',\n'.join(f'    "{k}", [{k}]' for k in measures)+')')
    (dest/'Measures.dax').write_text('\n'.join(lines)+'\n')
    def projection(field):
        assert field in cols or field in measures
        role='Measure' if field in measures else 'Column'
        return {'field':{role:{'Expression':{'SourceRef':{'Entity':table}},'Property':field}},'queryRef':table+'.'+field,'nativeQueryRef':field}
    for j,(kind,axis,values) in enumerate(charts):
        vid=f'ee8b2837223d174c{int(d["number"]):02d}{j:02d}'
        x,y,w,h=[(18,18,610,330),(650,18,610,330),(18,370,610,330),(650,370,610,330)][j]
        bindings={'Values':[axis]+values} if kind=='tableEx' else {'Category':[axis],'Series':[split],'Y':values}
        state={key:{'projections':[projection(v) for v in fields]} for key,fields in bindings.items()}
        vis={'visualType':kind,'query':{'queryState':state},'drillFilterOtherVisuals':True}
        if kind!='tableEx':
            vis['query']['sortDefinition']={'sort':[{'field':projection(axis)['field'],'direction':'Ascending'}]}
        save(page/'visuals'/vid,'visual.json','item/report/definition/visualContainer/2.1.0',name=vid,position=dict(x=x,y=y,z=j,width=w,height=h,tabOrder=j),visual=vis)

LABELS={
    'recall':('Cases found %',rate),'precision':('Alerts confirmed %',rate),
    'false_alerts':('False positives',count),'net':('Estimated net NZD',money),
    'conversion':('Checkout conversion',rate),'help_rate':('Help contacts %',rate),
    'visitors':('Assigned visitors',count),'orders':('Converted visitors',count),
    'missed_units':('Lost units',count),'cost':('Policy cost NZD',money),
    'holding':('Holding cost NZD',money),'lost_margin':('Lost margin NZD',money),
    'cases':('Reached stage',count),'difference':('Stage gap',count),
    'step_rate':('Step conversion',rate),'overall':('From start %',rate),
    'retention':('Repeat purchase %',rate),'active':('Returning buyers',count),
    'starters':('First buyers',count),'inactive':('Not active',count),
    'contribution':('Contribution NZD',money),'change':('Change NZD',money),
    'units':('Expected units',count),'price':('Unit quote NZD','"$"0.00')
}
RATIOS={'precision':('true_alerts','reviewed'),'conversion':('orders','visitors'),
        'help_rate':('contacts','visitors'),'step_rate':('cases','prior'),
        'overall':('cases','starts'),'retention':('active','starters')}


def total(key):
    return "SUM('Study'["+key+"])"

TITLES=[
    'NZ banking transaction fraud detection',
    'A/B testing and experiment analysis | Online checkout',
    'Retail supply chain and inventory optimisation',
    'Harbourline | Loan application conversion funnel',
    'PlatefulNZ | RFM segmentation and cohort retention',
    'Competitor pricing and demand elasticity'
]
TRY=[
    'Compare 3 and 12 reviews per day. Check both confirmed cases and false alerts before valuing the extra reviews.',
    'Compare the overall result with each device. A conversion increase is not the only release criterion. Inspect the upper confidence bound for support demand.',
    'Select zero buffer, then compare it with the validation choice. Look at lost units, average stock and cost separately. The fill target is for the full portfolio.',
    'Compare the mobile and assisted channels at document submission. Then separate underwriting declines from handoff delays in the queue audit.',
    'Compare the four customer groups, then open month 3. Use the heatmap to see why later cohorts must be excluded from that rate.',
    'Compare C15 at current, list and target prices. Change the demand response and switch customers to see the effect on volume and contribution.'
]
TOOLS=['Python, SQLite, scikit-learn, pandas','Python, SQLite, SciPy, statsmodels',
       'Python, SQLite, NumPy, pandas','Python, SQLite, pandas',
       'Python, SQLite, scikit-learn, pandas','Python, SQLite, SciPy, statsmodels']


def render(root):
    results=root/'results'
    d=json.loads((results/'analysis.json').read_text(encoding='utf8'))
    i=int(d['number'])-1
    d['tools']=TOOLS[i]
    d['fullTitle']=TITLES[i]
    filename=['summary','inference','summary','queue_audit','summary','sensitivity'][i]
    with (results/(filename+'.csv')).open(encoding='utf8') as f:
        d['detail']=list(csv.DictReader(f))
    if i==2:
        with (results/'supplier_delay.csv').open(encoding='utf8') as f:
            d['stress']=list(csv.DictReader(f))
    if i==5:
        with (results/'market_weeks.csv').open(encoding='utf8') as f:
            d['weeks']=list(csv.DictReader(f))
    tmpl=(root/'dashboard.template').read_text(encoding='utf8')
    raw=json.dumps(d,ensure_ascii=True,allow_nan=False).replace('<',r'\u003c')
    html=tmpl.replace('@@DATA@@',raw).replace('@@TITLE@@',TITLES[i])
    (root/'Dashboard.html').write_text(html,encoding='utf8')
    powerbi(root,d)
    v=d['views'][0]
    table='| '+' | '.join(v['headers'])+' |\n|'+'---|'*len(v['headers'])+'\n'
    table+='\n'.join('| '+' | '.join(map(str,r))+' |' for r in v['rows'])
    process='\n'.join(f'{j}. {s}' for j,s in enumerate(d['method'],1))
    files=', '.join(f'[{p.stem}](results/{p.name})' for p in sorted(results.glob('*.csv')))
    dependency=(' Keep this folder beside the original orders.csv and economics.csv. The build checks their reconciliation.' if i==5 else '')
    text=f"""# {TITLES[i]}

**{d['author']} | Independent study | Synthetic data**  
{TOOLS[i]}, Power BI and DAX. All amounts are NZD. No employer records or actual business outcomes.

## {d['question']}

**{d['headline']}.** {d['decision']}

{v['finding']}

{table}

{v['note']}

**[Forecasting extension](forecast/README.md)**: Compare three daily demand forecasts, test their effect on lost sales and inventory cost, and repeat the test under supplier delays.

## Power BI dashboard

[![Power BI: how larger inventory buffers change unfilled demand, policy cost and holding cost](screenshots/Inventory_Planning.png)](screenshots/Inventory_Planning.png?raw=true)

## Demand forecasting

In the simulation, repeating last week's demand cost least with reliable deliveries. Weekday regression had the lowest forecast error and cost least when deliveries were delayed. [Review the backtest](forecast/README.md) or [open the forecast report](forecast/PowerBI/Demand_Forecast.pbix).

![Power BI: forecast accuracy and inventory costs with standard and delayed deliveries](forecast/screenshots/Demand_Forecast.png)

## Explore

![{TITLES[i]} dashboard](Preview.png)

Open **Dashboard.html** locally in a browser. No login, connection or Python installation is needed to use it. {TRY[i]}

## How the analysis works

{process}

## Reproduce and check

Use Python 3.12 in a fresh environment in this directory.{dependency} The seeded generator in [build.py](build.py) creates inputs in memory. [analysis.sql](analysis.sql) runs in SQLite. Assertions stop the build on failed checks.

~~~sh
python -m pip install -r requirements.txt
python build.py
~~~

Result tables: {files}. Summary grain: one row per {d['axis']} and {d['split']}. Rates in CSV files are proportions, not percentages. The HTML, Power BI source and this overview are generated. Edit the sources before rebuilding.

## Power BI

[Open the standalone Power BI report](PowerBI/Inventory_Planning.pbix). The PBIX contains the refreshed synthetic snapshot and the revised Desktop layout. Rebuilding the source does not update this snapshot.

Open PowerBI/Study.pbip with its Report and SemanticModel folders intact. Refresh the embedded summary and compare the table with [the SQL and Python output](results/summary.csv). [Measures.dax](PowerBI/Measures.dax) is a grouped query. Where alternative scenarios, stages or cohort ages repeat the same population, measures suppress misleading totals. For a live CSV connection set the text parameter SourcePath to the absolute path of summary.csv and use [the optional query](PowerBI/Refresh-from-CSV.pq).

The Power BI report shows the core summary, not every diagnostic in the HTML.
"""
    (root/'README.md').write_text(text.replace('  \n','\n\n'),encoding='utf8')


if __name__=='__main__':
    render(Path(__file__).resolve().parent)
