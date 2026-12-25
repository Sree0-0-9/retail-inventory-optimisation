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
dec='0.00'
def create(res, kind):
    assert kind=='inventory'
    import pandas as pd
    datasets={}
    for name in ["summary","comparison","validation","daily","supplier_delay","weekly"]:
        loc=res/'results'/name
        if loc.with_suffix('.csv').exists():
            df=pd.read_csv(loc.with_suffix('.csv'))
            datasets[name]=json.loads(df.to_json(orient='records',double_precision=9))
        else:
            datasets[name]=json.loads(loc.with_suffix('.json').read_text())
    html=(res/'dashboard.template').read_text(encoding='utf8')
    data=json.dumps(datasets,allow_nan=False,separators=(',',':')).replace('<',r'\u003c')
    (res/'Dashboard.html').write_text(html.replace('/*DATA*/',data),encoding='utf8')
    d={'number':'09','title':'Retail forecasting','axis':'sku','split':'method'}
    source='results/summary.csv'
    axis,split=d['axis'],d['split']
    table='Study'
    title=d['title']
    with (res/source).open(encoding='utf8') as file:
        cols=next(csv.reader(file))
    types=['s' if c in (axis,split,'sensitivity') else 'd' for c in cols]
    measures={
        'Weighted error':("IF(HASONEVALUE('Study'[method]), DIVIDE(SUM('Study'[absolute_error]), SUM('Study'[units])))",rate),
        'Cost NZD':("IF(HASONEVALUE('Study'[method]), SUM('Study'[holding])+SUM('Study'[lost_margin])+SUM('Study'[ordering]))",money),
        'Lost units':("IF(HASONEVALUE('Study'[method]), SUM('Study'[lost]))",count),
        'Unit fill':("IF(HASONEVALUE('Study'[method]), DIVIDE(SUM('Study'[filled]), SUM('Study'[units])))",rate),
        'Mean absolute error':("IF(HASONEVALUE('Study'[method]), DIVIDE(SUM('Study'[absolute_error]),SUM('Study'[n])))",dec),
        'Root mean squared error':("IF(HASONEVALUE('Study'[method]), SQRT(DIVIDE(SUM('Study'[squared_error]), SUM('Study'[n]))))",dec),
    }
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
