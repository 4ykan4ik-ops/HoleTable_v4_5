"""Read-only local API probe. No document paths or geometry intentionally exported."""
import sys, platform, struct
from pathlib import Path
from datetime import datetime
lines=[str(datetime.now()),sys.version,platform.platform(),f'Python: {struct.calcsize("P")*8} bit']

def probe(label, fn):
    try:
        obj=fn()
        lines.append(f'{label}: OK' if obj is not None else f'{label}: None')
        return obj
    except Exception as e:
        # Avoid COM error description: it may contain a private path.
        lines.append(f'{label}: ERROR {type(e).__name__}; HRESULT={getattr(e,"hresult",None)}')
        return None

def methods(label,obj,names):
    if obj is None:return
    lines.append(f'[{label}]')
    for name in names.split():
        try:
            # Check generated wrappers without invoking mutating methods.
            present=(name in dir(obj) or name in getattr(obj,'_prop_map_get_',{}) or name in getattr(obj,'_prop_map_put_',{}))
            lines.append(f'  {name}: {"present" if present else "not in wrapper"}')
        except Exception as e:lines.append(f'  {name}: {type(e).__name__}')

from kompas import Kompas
k=probe('Connect API5/API7',Kompas)
if k:
    methods('API5 app',k.a5,'ActiveDocument2D GetIterator GetParamStruct ksGetApplication7')
    doc=probe('API7 ActiveDocument',lambda:k.a7.ActiveDocument)
    if doc is not None:
        dt=probe('API7 DocumentType',lambda:int(doc.DocumentType))
        if dt is not None:lines.append(f'DocumentType value: {dt}')
        methods('API7 document',doc,'DocumentType PathName Active ReadOnly')
        if dt==1:
            d5=probe('API5 ActiveDocument2D',k.active5)
            methods('API5 drawing',d5,'ksGetDocumentType ksGetViewNumber ksGetViewReference ksOpenView ksGetObjParam ksText ksLineSeg ksTable ksEndObj ksUndoContainer ksDeleteObj')
            d2=probe('API7 IKompasDocument2D',lambda:k.cast(doc,'IKompasDocument2D'))
            views=probe('API7 Views',lambda:d2.ViewsAndLayersManager.Views) if d2 is not None else None
            view=probe('API7 ActiveView',lambda:views.ActiveView) if views is not None else None
            if view is not None:
                methods('API7 view',view,'Number Angle Scale X Y Current Update LocalCoordinateSystems2D')
                for name in ('Number','Angle','Scale'):
                    value=probe('View '+name,lambda name=name:float(getattr(view,name)))
                    if value is not None:lines.append(f'  {name} value: {value:g}')
                av=probe('API7 IAssociationView',lambda:k.cast(view,'IAssociationView'))
                methods('API7 association',av,'SourceFileName AssociationObjects GetAssociationObjects')
            if views is not None:
                methods('API7 views',views,'ActiveView Count View ViewByNumber')
                system=probe('System view',lambda:k.find_view(views,0))
                if system is not None:
                    container=probe('System IDrawingContainer',lambda:k.cast(system,'IDrawingContainer'))
                    if container is not None:
                        methods('DrawingTexts',probe('DrawingTexts',lambda:container.DrawingTexts),'Add Count')
                        methods('LineSegments',probe('LineSegments',lambda:container.LineSegments),'Add Count')
                    sym=probe('System ISymbols2DContainer',lambda:k.cast(system,'ISymbols2DContainer'))
                    if sym is not None:methods('DrawingTables',probe('DrawingTables',lambda:sym.DrawingTables),'Add Count')
            size=probe('Sheet size',k.sheet_size)
            if size is not None:lines.append('  W/H: '+repr(size))
            d21=probe('IKompasDocument2D1',lambda:k.cast(doc,'IKompasDocument2D1'))
            methods('API7 2D1',d21,'GetObjectsGabarit')
            if view is not None:
                bounds=probe('View bounds',lambda:k.object_bounds(view))
                if bounds is not None:lines.append('  bounds: '+repr(bounds))
            info=probe('view_info',k.view_info)
            if info is not None:lines.append('Active drawing/view metadata: OK')
            it=probe('API5 GetIterator',k.a5.GetIterator)
            methods('API5 iterator',it,'ksCreateIterator ksMoveIterator ksDeleteIterator')
            # Query interface availability only; never open files or alter drawings.
            for name in ('IKompasDocument3D','IModelContainer','IHole3D','IExtrusion','IDrawingContainer'):
                lines.append(f'API7 type {name}: {"present" if name in dir(k.api7) or name in getattr(k.api7,"NamesToIIDMap",{}) else "not in wrapper"}')
        elif dt is not None:
            # Try only the interfaces of the already active model, no document opening.
            model=probe('API7 IKompasDocument3D',lambda:k.cast(doc,'IKompasDocument3D'))
            part=probe('TopPart',lambda:model.TopPart) if model is not None else None
            c=probe('IModelContainer',lambda:k.cast(part,'IModelContainer')) if part is not None else None
            methods('API7 model container',c,'Holes3D Objects Threads FeaturePatterns')
            holes=probe('Holes3D',lambda:c.Holes3D) if c is not None else None
            if holes is not None:
                count=probe('Holes count',lambda:int(holes.Count))
                if count:
                    for i in range(count):
                        try:
                            h0=k.cast(__import__('kompas').indexed(holes,'Hole3D',i),'IHole3D')
                            lines.append(f'H{i+1}: ShowThread={bool(h0.ShowThread)}; HoleType={int(h0.HoleType)}; DepthType={int(h0.DepthType)}')
                            if h0.ShowThread:
                                t=k.cast(h0.Thread,'IThread');tp=k.cast(t,'IThreadsParameters')
                                # Only the basename, no path or model names.
                                std=str(tp.ThreadStandardFileName or '').replace('\\','/').split('/')[-1]
                                lines.append(f'  standard={std!r}; Standard={__import__("kompas").thread_catalog_property(tp,"Standard")!r}; Designation={__import__("kompas").thread_catalog_property(tp,"Designation")!r}; nominal={tp.Diameter}; pitch={tp.Pitch}; length={t.Lenght}; auto={t.AutoLenght}')
                        except Exception as e:lines.append(f'H{i+1}: ERROR {type(e).__name__}')
                    h=probe('IHole3D sample',lambda:k.cast(k.collection(holes,'Hole3D')[0],'IHole3D'))
                    methods('API7 hole',h,'Name Valid Diameter Depth DepthType EndFaceType EndFaceAngle HoleType HoleParameters ShowThread Thread Update')
                    if h is not None:
                        t=probe('Hole Thread',lambda:h.Thread)
                        if t is not None:
                            t=probe('IThread',lambda:k.cast(t,'IThread'))
                            methods('API7 thread',t,'LeftThread AutoLenght Lenght')
                            tp=probe('IThreadsParameters',lambda:k.cast(t,'IThreadsParameters')) if t is not None else None
                            methods('API7 thread parameters',tp,'Diameter Pitch Internal ThreadStandardFileName GetThreadStandard Standard Designation')
            if c is not None:
                patterns=probe('FeaturePatterns',lambda:c.FeaturePatterns)
                if patterns is not None:
                    methods('FeaturePatterns',patterns,'Count FeaturePattern')
                    cnt=probe('Pattern count',lambda:int(patterns.Count))
                    if cnt is not None:
                        lines.append(f'Pattern count: {cnt}')
                        for i in range(cnt):
                            p=probe(f'Pattern {i+1}',lambda i=i:k.cast(__import__('kompas').indexed(patterns,'FeaturePattern',i),'IFeaturePattern'))
                            if p is not None:
                                methods('Pattern',p,'InitialObjects GetExemplarsCounts Exemplar InstanceDeletedIndexes')
                                dims=probe('GetExemplarsCounts',p.GetExemplarsCounts)
                                if dims is not None:lines.append('Counts: '+repr(dims))
s='\n'.join(lines)+'\n'
Path(__file__).with_name('diagnostic.txt').write_text(s,encoding='utf-8')
print(s)
