"""Experimental COM adapter for KOMPAS v25. No PowerShell. No automatic saves."""
import os, math, re
from dataclasses import replace
from core import Feature, f, slot, rectangle, thread_size, managed_name, closed_profiles, is_metric, MarkFont, paper_size, table_layout, spec_key, thread_standard_description, coordinate_table, appended_sheet_offsets, paginate_table_rows, a4_safe_area, pipe_designation, resolve_thread_designation, native_designation
from thread_standards import family as thread_family, native_family
from view_geometry import ViewFrame, arc_extrema

def get(o,n,*args):
    v=getattr(o,n)
    return v(*args) if args else v

def optional(o,n,default=None):
    try:return getattr(o,n)
    except Exception:return default

def thread_catalog_property(o,n):
    """v25 introduced Standard and Designation; allow a late-bound read if
    a cached generated wrapper does not expose a new property. Read only."""
    v=optional(o,n,'')
    if v:return str(v).strip()
    try:
        from win32com.client import dynamic
        return str(getattr(dynamic.Dispatch(o._oleobj_),n) or '').strip()
    except Exception:return ''

def indexed(o,n,*args):
    try:return getattr(o,n)(*args)
    except Exception:return getattr(o,'Get'+n)(*args)

def items(value):
    return [] if value is None else list(value) if isinstance(value,(tuple,list)) else [value]

def identity(obj):
    raw=getattr(obj,"_oleobj_",obj)
    try:
        import pythoncom
        return raw.QueryInterface(pythoncom.IID_IUnknown)
    except (ImportError,AttributeError):return raw

def same(a,b):
    return identity(a)==identity(b) if hasattr(a,"_oleobj_") and hasattr(b,"_oleobj_") else a is b

def check(v,msg):
    if not v:raise RuntimeError(msg)
    return v

def pathkey(p):return os.path.normcase(os.path.abspath(p))

class Kompas:
    def __init__(self, assume_metric=False):
        from connection import connect
        self.log=[];self.assume_metric=assume_metric;self.created_tables=[]
        self.a5,self.a7,self.api7,self.c3,self.cache,self.iid_dispatch=connect()
    def cast(self,o,n):
        from connection import bind
        return bind(o,self.api7,n,self.cache,self.iid_dispatch)
    def collection(self,c,n,*args):
        return [indexed(c,n,i) for i in range(int(c.Count))]
    def active5(self):return self.a5.ActiveDocument2D()
    def view_info(self, number=None):
        # Use API7 for document type and view metadata; API5 only for legacy graphics.
        active=self.a7.ActiveDocument
        check(active is not None,'Нет активного документа')
        check(int(active.DocumentType)==1,'Откройте CDW')
        doc=self.cast(active,'IKompasDocument2D')
        views=doc.ViewsAndLayersManager.Views
        view=views.ActiveView if number is None else self.find_view(views,number)
        check(view is not None,'Нет активного вида')
        v=int(view.Number);check(v>0,'Сделайте ассоциативный вид текущим')
        frame=ViewFrame(float(view.Scale),float(view.Angle),float(view.X),float(view.Y))
        d=self.active5();check(d is not None,'Нет активного 2D документа API5')
        return d,v,frame
    def read_model(self):
        self.log=[]
        active=self.a7.ActiveDocument
        check(active is not None,'Откройте модель детали M3D')
        self.source=str(active.PathName)
        check(self.source.lower().endswith('.m3d'),'Для этой вкладки откройте и сохраните модель детали M3D')
        self.model=self.cast(active,'IKompasDocument3D'); self.part=self.model.TopPart
        self.container=self.cast(self.part,'IModelContainer')
        try:self.features=self.scan_features()
        finally:self.model.Active=True
        return self.features
    def find_view(self,views,number):
        return check(next((v for v in self.collection(views,'View') if int(v.Number)==number),None),'Вид не найден: '+str(number))
    def available_views(self):
        active=self.a7.ActiveDocument
        check(active is not None and int(active.DocumentType)==1,'Сделайте чертёж CDW активным в КОМПАС')
        views=self.cast(active,'IKompasDocument2D').ViewsAndLayersManager.Views
        out=[]
        for v in self.collection(views,'View'):
            if int(v.Number)<=0:continue
            try:
                av=self.cast(v,'IAssociationView')
                if str(av.SourceFileName).lower().endswith('.m3d'):
                    out.append((int(v.Number),str(optional(v,'Name','')),float(v.Angle),float(v.Scale)))
            except Exception:continue
        return out,int(views.ActiveView.Number)
    def read(self, number=None, choose_source=None, review_links=False):
        self.log=[]; self.d5,self.vn,self.frame=self.view_info(number)
        self.scale=self.frame.scale
        self.log.append(f'Вид {self.vn}: угол {self.frame.angle:g}°, масштаб {self.scale:g}')
        self.doc=self.cast(self.a7.ActiveDocument,'IKompasDocument2D')
        self.drawing=str(self.doc.PathName);check(os.path.isabs(self.drawing),'Сначала сохраните копию чертежа')
        views=self.doc.ViewsAndLayersManager.Views
        matches=[]
        for i in range(int(views.Count)):
            v=indexed(views,'View',i)
            if int(v.Number)==self.vn:matches.append(v)
        check(len(matches)==1,'Вид не найден в API7')
        self.av=self.cast(matches[0],'IAssociationView')
        source=str(self.av.SourceFileName)
        check(source.lower().endswith('.m3d'),'Поддерживается ассоциативный вид детали M3D')
        if not os.path.isabs(source):source=os.path.join(os.path.dirname(self.drawing),source)
        if not os.path.isfile(source) and choose_source is not None:
            chosen=choose_source(source)
            if chosen:source=chosen;self.log.append('Модель выбрана пользователем; проверьте соответствие исходному виду.')
        self.source=source
        docs=self.a7.Documents;model=None
        for i in range(int(docs.Count)):
            d=indexed(docs,'Item',i)
            if pathkey(str(optional(d,'PathName','')))==pathkey(source):model=d;break
        opened_here=model is None
        if opened_here:
            check(os.path.isfile(source),'Связанная модель недоступна: '+source)
            model=docs.Open(source,False,True)
        self.model=self.cast(model,'IKompasDocument3D'); self.part=self.model.TopPart
        self.container=self.cast(self.part,'IModelContainer')
        try:
            self.features=self.scan_features()
            self.associations,self.linked_arcs=self.read_associations()
            if review_links:
                self.review_associations,_=self.read_associations(loose=True)
        finally:
            if opened_here:
                try:model.Close(0)
                except Exception as e:self.log.append('Закрытие модели-источника: '+str(e))
            self.doc.Active=True
        _,v,frame=self.view_info(self.vn);check(v==self.vn and frame==self.frame,'Текущий вид изменился')
        self.circles=self.read_circles();self.profiles=self.read_profiles(matches[0]);self.view_bounds=self.read_view_bounds(matches[0]);self.snapshot=self.signature()
        self.log.append(f'Габариты вида в СК вида: X={f(self.view_bounds[0])}…{f(self.view_bounds[2])}; Y={f(self.view_bounds[1])}…{f(self.view_bounds[3])}')
        return self.features,self.circles
    def refresh_review_model(self):
        """Read source again without altering the current review or writing anything."""
        fresh=Kompas(assume_metric=self.assume_metric)
        try:
            fresh.read(self.vn,lambda _:self.source,review_links=True)
            check(pathkey(fresh.drawing)==pathkey(self.drawing) and pathkey(fresh.source)==pathkey(self.source),'Изменился чертёж или источник; выполните новый анализ')
            check(fresh.frame==self.frame and fresh.snapshot==self.snapshot and fresh.profiles==self.profiles and fresh.view_bounds==self.view_bounds,'Геометрия вида изменилась; выполните новый анализ чертежа')
            self.log.append(f'Повторное чтение модели: {len(fresh.features)} операций, {len(fresh.associations)} связанных контуров')
            return fresh.features,fresh.review_associations
        finally:self.log.extend(fresh.log)

    def read_associations(self,loose=False):
        """Use operation/edge association while source is open; no invented links."""
        result={};arc_refs=set();failures=0
        for a in self.features:
            if a.obj is None or a.profile or a.radius<=0:continue
            sources=[a.obj]
            try:
                ft=self.cast(a.obj,'IFeature7')
                sources.extend(items(indexed(ft,'ModelObjects',self.c3.o3d_edge)))
            except Exception:pass
            for source in sources:
                try:objects=items(indexed(self.av,'AssociationObjects',source))
                except Exception:failures+=1;continue
                for obj in objects:
                    try:
                        try:c=self.cast(obj,'ICircle');is_arc=False
                        except Exception:c=self.cast(obj,'IArc');is_arc=True
                        r=float(c.Radius);ref=int(c.Reference)
                        if int(c.Style)!=1 or r<=0:continue
                        radius_matches=any(abs(r-q)<=1e-4 for q in (a.radii or (a.radius,)))
                        # For review only, offer actual model-edge links even if the radius differs.
                        # Never use an unrelated operation-level contour without a radius match.
                        if not radius_matches and (not loose or source is a.obj):continue
                        result.setdefault(ref,set()).add(a.id)
                        if is_arc:arc_refs.add(ref)
                    except Exception:continue
        self.log.append(f'Ассоциативных круговых контуров ({"расширенный поиск" if loose else "точное совпадение"}): {len(result)}; дуг: {len(arc_refs)}; недоступных обращений: {failures}')
        return result,arc_refs

    def read_circles(self):
        d,v,_=self.view_info(self.vn)
        # Read the selected view explicitly. API7 collection avoids dependence on
        # the active view. Keep the known API5 iterator as a compatibility fallback.
        try:
            doc=self.cast(self.a7.ActiveDocument,'IKompasDocument2D')
            target=self.find_view(doc.ViewsAndLayersManager.Views,v)
            c=self.cast(target,'IDrawingContainer');out=[]
            for o in self.collection(c.Circles,'Circle'):
                r=float(o.Radius)
                if r>0:out.append((int(o.Reference),float(o.Xc),float(o.Yc),r,int(o.Style)))
            if getattr(self,'linked_arcs',set()):
                try:
                    for o in self.collection(c.Arcs,'Arc'):
                        if int(o.Reference) in self.linked_arcs and float(o.Radius)>0 and int(o.Style)==1:
                            out.append((int(o.Reference),float(o.Xc),float(o.Yc),float(o.Radius),int(o.Style)))
                except Exception as e:self.log.append('Ассоциативные дуги: '+str(e))
            if out:return sorted(out)
        except Exception as e:self.log.append('Коллекция окружностей API7: '+str(e)+'; резервный API5')
        it=self.a5.GetIterator();p=self.a5.GetParamStruct(20);out=[];seen=set()
        if not it.ksCreateIterator(2,0):return out
        try:
            r=int(it.ksMoveIterator('F'))
            while r:
                check(r not in seen and len(seen)<20000,'Ошибка итератора');seen.add(r)
                if int(d.ksGetViewNumber(r))==v:
                    p.Init();check(d.ksGetObjParam(r,p,-7),'Не прочитана окружность')
                    if p.rad>0:out.append((r,float(p.xc),float(p.yc),float(p.rad),int(p.style)))
                r=int(it.ksMoveIterator('N'))
        finally:it.ksDeleteIterator()
        return sorted(out)
    def read_profiles(self,view):
        try:
            c=self.cast(view,'IDrawingContainer')
            arcs=[a for a in self.collection(c.Arcs,'Arc') if int(a.Style)==1]
            lines=[a for a in self.collection(c.LineSegments,'LineSegment') if int(a.Style)==1]
            a=[tuple(float(getattr(o,k)) for k in ('Xc','Yc','Radius','X1','Y1','X2','Y2','X3','Y3')) for o in arcs]
            l=[((float(o.X1),float(o.Y1)),(float(o.X2),float(o.Y2))) for o in lines]
            if len(a)+len(l)>20000:raise RuntimeError('Слишком много контурных объектов')
            return sorted(closed_profiles(a,l))
        except Exception as e:self.log.append('Контуры вида: '+str(e));return []
    def read_view_bounds(self,view):
        """Return local view bounds (minX,minY,maxX,maxY), independent of sheet rotation."""
        c=self.cast(view,'IDrawingContainer');xs=[];ys=[]
        def add(x,y):
            x=float(x);y=float(y)
            if math.isfinite(x) and math.isfinite(y):xs.append(x);ys.append(y)
        try:
            for o in self.collection(c.Circles,'Circle'):
                x=float(o.Xc);y=float(o.Yc);r=abs(float(o.Radius))
                add(x-r,y-r);add(x+r,y+r)
        except Exception as e:self.log.append('Границы окружностей вида: '+str(e))
        try:
            for o in self.collection(c.Arcs,'Arc'):
                pts=arc_extrema(o.Xc,o.Yc,o.Radius,o.X1,o.Y1,o.X2,o.Y2,optional(o,'X3',None),optional(o,'Y3',None))
                for x,y in pts:add(x,y)
        except Exception as e:self.log.append('Границы дуг вида: '+str(e))
        try:
            for o in self.collection(c.LineSegments,'LineSegment'):
                add(o.X1,o.Y1);add(o.X2,o.Y2)
        except Exception as e:self.log.append('Границы отрезков вида: '+str(e))
        if xs and ys:
            return min(xs),min(ys),max(xs),max(ys)
        # Fallback: transform the sheet-aligned gabarit back into the view frame.
        try:
            x1,y1,x2,y2=self.object_bounds(view)
            local=[self.frame.from_sheet(x,y) for x,y in ((x1,y1),(x1,y2),(x2,y1),(x2,y2))]
            return min(x for x,y in local),min(y for x,y in local),max(x for x,y in local),max(y for x,y in local)
        except Exception as e:
            raise RuntimeError('Не удалось определить габариты вида для координатной таблицы: '+str(e)) from e
    def coordinate_table(self,labels):
        return coordinate_table(labels,self.view_bounds)

    def signature(self):return tuple(self.circles)
    def scan_features(self):
        out=[]
        try: holes=self.collection(self.container.Holes3D,'Hole3D')
        except Exception as e: self.log.append('Коллекция отверстий: '+str(e));holes=[]
        for i,raw in enumerate(holes):
            try:
                h=self.cast(raw,'IHole3D');out.append(self.hole(h,'H'+str(i+1)))
            except Exception as e:
                self.log.append('Отверстие '+str(i+1)+': '+str(e));out.append(Feature('H'+str(i+1),str(optional(raw,'Name','Отверстие')),'Отверстие','Параметры не прочитаны',0,False,raw,str(e)))
        try:
            raw=indexed(self.container,'Objects',self.c3.o3d_cutExtrusion)
            for i,obj in enumerate(items(raw)):
                try:out.extend(self.cut(self.cast(obj,'IExtrusion'),'E'+str(i+1)))
                except Exception as e:
                    self.log.append('Вырез '+str(i+1)+': '+str(e));out.append(Feature('E'+str(i+1),str(optional(obj,'Name','Вырез')),'Вырез','Параметры не прочитаны',0,False,obj,str(e)))
        except Exception as e:self.log.append('Чтение вырезов: '+str(e))
        # Read pattern instances via actual exposed operation objects, never multiply
        # a seed by nominal grid size (deleted/modified/base instances differ).
        self.pattern_report=[]
        self.scan_patterns(out)
        def order(a):
            try:return int(self.cast(a.obj,'IFeature7').OrderNumber)
            except Exception:return 10**9
        out.sort(key=order)
        for i,a in enumerate(out,1):
            a.number=i
            try:
                ft=self.cast(a.obj,'IFeature7');a.stamp=ft.UpdateStamp
                if ft.Excluded or ft.IsRollBacked:a.complete=False;a.provisional=False;a.warning='Исключено из расчёта / ниже конца построения'
            except Exception:pass
        return out
    def scan_patterns(self,out):
        try: patterns=self.collection(self.container.FeaturePatterns,'FeaturePattern')
        except Exception as e:
            self.log.append('Массивы: коллекция недоступна: '+str(e));self.pattern_report.append(('Массивы','—','—','Коллекция не прочитана'));return
        for pi,raw in enumerate(patterns,1):
            name=str(optional(raw,'Name',f'Массив {pi}'));read=0;unknown=0;present=0
            try:
                p=self.cast(raw,'IFeaturePattern')
                feature=self.cast(raw,'IFeature7')
                if optional(feature,'Excluded',False) or optional(feature,'IsRollBacked',False):
                    self.pattern_report.append((name,'—','0','Исключён из расчёта'));continue
                src=items(p.InitialObjects);source=', '.join(str(optional(o,'Name','?')) for o in src)
                # pywin32 exposes output arguments as a tuple. Support BOOL at either end.
                result=p.GetExemplarsCounts()
                if len(result)==3:
                    if isinstance(result[0],bool):valid,n1,n2=result
                    elif isinstance(result[-1],bool):n1,n2,valid=result
                    else:raise ValueError('Неоднозначный формат GetExemplarsCounts: '+repr(result))
                    check(valid,'GetExemplarsCounts вернул False')
                elif len(result)==2:n1,n2=result
                else:raise ValueError('Неизвестный формат GetExemplarsCounts')
                n1,n2=int(n1),int(n2);check(0<n1*n2<=20000 and n1>0 and n2>0,'Некорректный размер массива')
                for i in range(1,n1+1):
                    for j in range(1,n2+1):
                        try:
                            ex=indexed(p,'Exemplar',i,j)
                            if ex is None:continue
                            ef=self.cast(ex,'IFeature7')
                            if optional(ef,'Excluded',False) or optional(ef,'IsRollBacked',False) or optional(ef,'Valid',True)==False:continue
                            present+=1
                            candidates=[]
                            # An exemplar can expose its operation objects (including modified ones).
                            for typ,iface in ((self.c3.o3d_Hole3D,'IHole3D'),(self.c3.o3d_cutExtrusion,'IExtrusion')):
                                try:candidates.extend((o,iface) for o in items(indexed(ef,'ModelObjects',typ)))
                                except Exception:pass
                            # Some installations expose operation copies as children in
                            # the operational tree rather than as ModelObjects.
                            try:
                                children=items(indexed(ef,'SubFeatures',0,True,False))
                                for child in children:
                                    cf=self.cast(child,'IFeature7')
                                    if optional(cf,'Excluded',False) or optional(cf,'IsRollBacked',False):continue
                                    typ=int(cf.FeatureType)
                                    iface={self.c3.o3d_Hole3D:'IHole3D',self.c3.o3d_cutExtrusion:'IExtrusion'}.get(typ)
                                    if iface:candidates.append((child,iface))
                            except Exception:pass
                            # Some wrappers expose a single hole directly.
                            if not candidates:
                                try:
                                    h=self.cast(ex,'IHole3D');float(h.Diameter);candidates=[(h,'IHole3D')]
                                except Exception:pass
                            if not candidates:unknown+=1;continue
                            for o,iface in candidates:
                                existing=next((a for a in out if a.obj is not None and same(o,a.obj)),None)
                                if existing is not None:
                                    if not any(same(o,b) for b in src):existing.instance=True;existing.warning='Экземпляр массива; имя не изменяется. '+existing.warning
                                    continue
                                fid=f'P{pi}.{i}.{j}.{read+1}'
                                op=self.cast(o,iface)
                                fs=[self.hole(op,fid)] if iface=='IHole3D' else self.cut(op,fid)
                                for a in fs:
                                    a.instance=True;a.warning='Экземпляр массива; имя не изменяется. '+a.warning;out.append(a);read+=a.count
                        except Exception as e:unknown+=1;self.log.append(f'Массив {pi}, позиция {i},{j}: {e}')
                status=f'Позиций доступно: {present}/{n1*n2}; новых элементов прочитано: {read}; позиций без параметров: {unknown}'
                self.pattern_report.append((name,source or '—',str(read),status));self.log.append(f'{name}: {status}')
            except Exception as e:
                self.pattern_report.append((name,'—','—','Не прочитан: '+str(e)));self.log.append(f'Массив {pi}: {e}')
    def hole(self,h,id):
        d=float(h.Diameter);dt=int(h.DepthType);ht=int(h.HoleType);ok=bool(h.Valid) and d>0 and dt in (0,1) and ht in (0,1,2,3)
        depth='сквоз.' if dt==1 else ('глухое; h='+f(h.Depth)+' мм' if dt==0 else 'до объекта')
        kind={0:'Сквозное' if dt==1 else 'Глухое' if dt==0 else 'Отверстие',1:'С цековкой',2:'С зенковкой',3:'Цековка и зенковка',4:'Коническое',5:'Библиотечное'}.get(ht,'Неизвестный тип')
        sizes=['Ø'+f(d)+' мм',depth];r=d/2;note='';radii=[d/2];metric_unknown=False;standard=''
        if dt==0:
            ok=ok and float(h.Depth)>0
            # End face definition is retained, no inference of actual throughness.
            end=int(h.EndFaceType);sizes.append('дно '+{0:'плоское',1:'коническое',2:'сферическое'}.get(end,str(end)))
            if end==1:sizes.append('угол дна '+f(h.EndFaceAngle)+'°')
        if ht in (1,2,3):
            interface={1:'ISpotfacingHoleParameters',2:'ICountersinkHoleParameters',3:'ICountersinkSpotfacingHoleParameters'}[ht]
            p=self.cast(h.HoleParameters,interface)
            if ht==1:
                dd=float(p.SpotfacingDiameter);z=float(p.SpotfacingDepth);sizes.append('цек. Ø'+f(dd)+'×'+f(z));r=max(r,dd/2);radii.append(dd/2);ok=ok and dd>d and z>0
            elif ht==2:
                dd=float(p.CountersinkDiameter);angle=float(p.CountersinkAngle);z=float(p.CountersinkDepth);sizes.append('зенк. Ø'+f(dd)+'×'+f(angle)+'°; hз='+f(z));r=max(r,dd/2);radii.append(dd/2);ok=ok and dd>d and angle>0 and z>0
            else:
                dd=float(p.SpotfacingCountersinkDiameter);z=float(p.SpotfacingDepth);angle=float(p.CountersinkAngle);sizes.append('цек./зенк. Ø'+f(dd)+'; hц='+f(z)+'; угол зенк. '+f(angle)+'°');r=max(r,dd/2);radii.append(dd/2);ok=ok and dd>d and z>0 and angle>0
        # ShowThread is the hole's explicit flag. Thread can return a prepared
        # interface even for an unthreaded hole; never infer threading from it.
        try: enabled=bool(h.ShowThread)
        except Exception as e:
            enabled=None;ok=False;note='Признак ShowThread не прочитан: '+str(e)
        self.log.append(f'{id}: HoleType={ht}; DepthType={dt}; ShowThread={enabled}') if hasattr(self,'log') else None
        if enabled is True:
            kind='Резьбовое' if ht==0 else 'Резьбовое, '+kind.lower()
            sizes[0]='Резьба не прочитана'
            try:
                t=self.cast(check(h.Thread,'Нет объекта резьбы'),'IThread');p=self.cast(t,'IThreadsParameters')
                nom=float(p.Diameter);pitch=float(p.Pitch);auto=bool(t.AutoLenght)
                file_token=str(optional(p,'ThreadStandardFileName','') or '').replace('\\','/').split('/')[-1]
                standard_values=[file_token,thread_catalog_property(p,'Standard')]
                try:
                    identifier=str(p.GetThreadStandard() or '')
                    if identifier:standard_values.append(identifier)
                except Exception:pass
                standard_raw=' | '.join(v for v in standard_values if v)
                length=0 if auto else float(t.Lenght)
                native=thread_catalog_property(p,'Designation')
                resolved,source=resolve_thread_designation(nom,pitch,standard_raw,native)
                # The optional override is only for truly unknown identifiers, never for
                # recognised non-metric standards or contradictory API designations.
                if not resolved and not native and not thread_family(standard_raw) and getattr(self,'assume_metric',False):
                    standard_raw=(standard_raw+' | метрическая (подтверждено пользователем)').strip(' |')
                    resolved,source=resolve_thread_designation(nom,pitch,standard_raw)
                metric_unknown=not bool(resolved)
                self.log.append(f'{id}: стандарт исходный={standard_raw!r}; номинал={nom}; шаг={pitch}; длина={length}; авто={auto}; Designation={native!r}; источник={source}') if hasattr(self,'log') else None
                sizes[0]=thread_size(nom,pitch,standard_raw,length,bool(t.LeftThread),auto,native_designation=native)
                radii.append(nom/2)
                description_raw=standard_raw
                if thread_family(standard_raw)=='whitworth' and native_family(resolved) in ('bsf','bsw'):
                    description_raw+=' | '+native_family(resolved).upper()
                standard=thread_standard_description(description_raw);note=standard
                ok=ok and bool(p.Internal) and nom>0 and pitch>0 and (auto or length>0) and bool(standard_raw)
                # AutoLenght=True is valid; Lenght is defined only for explicit length.
                # Preserve the mode, never invent a numeric length.
                if auto:
                    note+='; длина резьбы автоматически до конечной границы'
                self.log.append(f'{id}: параметры резьбы '+('прочитаны' if ok and not metric_unknown else 'требуют проверки')+f'; обозначение={sizes[0]}') if hasattr(self,'log') else None
            except Exception as e:ok=False;note='Резьба не прочитана: '+str(e)
        elif enabled is None:
            kind='Тип резьбы не определён'
        else:
            raw_std=str(optional(h,'Standard','') or '')
            match=re.search(r'(?:ГОСТ(?: Р)?|ISO|DIN|ANSI|ASME|BS|JIS)\s*[A-ZА-Я]*\s*\d+(?:[.\-:]\d+)*',raw_std,re.I)
            if match:standard=match.group(0)
        warning='Требуется проверка параметров' if not ok else ''
        if metric_unknown:warning=(warning+'; ' if warning else '')+'Тип или размер резьбы не определён по стандарту';ok=False
        return Feature(id,str(h.Name),kind,'; '.join(sizes),r,ok,h,note,warning=warning,thread_enabled=enabled,radii=tuple(sorted(set(radii))),metric_unknown=metric_unknown,standard=standard)
    def cut(self,e,id):
        if not e.Valid:return []
        # Export sketch to temporary fragment: do not enter editing mode.
        import tempfile
        sk=self.cast(e.Sketch,'ISketch')
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
            path=os.path.join(td,'profile.frw')
            check(sk.WriteToFragment(path),'Не экспортирован эскиз')
            d=self.a7.Documents.Open(path,False,True)
            try:
                fd=self.cast(d,'IKompasDocument2D');v=indexed(fd.ViewsAndLayersManager.Views,'View',0);c=self.cast(v,'IDrawingContainer')
                circles=self.collection(c.Circles,'Circle');arcs=self.collection(c.Arcs,'Arc');lines=self.collection(c.LineSegments,'LineSegment')
                circles=[a for a in circles if int(a.Style)==1];arcs=[a for a in arcs if int(a.Style)==1];lines=[a for a in lines if int(a.Style)==1]
                # Conservative: confirm sketch has no other principal primitives manually.
                a=[tuple(float(getattr(o,k)) for k in ('Xc','Yc','Radius','X1','Y1','X2','Y2','X3','Y3')) for o in arcs]
                l=[((float(o.X1),float(o.Y1)),(float(o.X2),float(o.Y2))) for o in lines]
                circle_r=[float(o.Radius) for o in circles]
            finally:
                try:d.Close(0)
                finally:d=fd=v=c=circles=arcs=lines=None
        if os.path.isdir(td):self.log.append('Временный фрагмент остался занят после закрытия; очистите каталог после выхода из КОМПАС: '+td)
        direction=int(e.Direction)
        # single-side only; exact enum is resolved from SDK constants when available
        normal=direction==0
        reverse=direction==1
        if not (normal or reverse):raise RuntimeError('Двусторонний или неопределённый вырез')
        typ=int(indexed(e,'ExtrusionType',normal));depth='сквоз.' if typ==1 else ('h='+f(indexed(e,'Depth',normal)) if typ==0 else 'до объекта')
        name=str(e.Name);note='';warning='По эскизу: проверьте конечную геометрию, уклон, фаску и резьбу';provisional=typ in (0,1) and (typ==1 or float(indexed(e,'Depth',normal))>0)
        if circle_r and not a and not l and max(circle_r)-min(circle_r)<=1e-6:
            r=circle_r[0];return [Feature(id,name,'Сквозное' if typ==1 else 'Глухое','Ø'+f(2*r)+' мм; '+depth,r,False,e,note,count=len(circle_r),provisional=provisional,warning=warning)]
        profiles=closed_profiles(a,l) if not circle_r else []
        if profiles and len(a)+len(l)==4*len(profiles):
            kind,w,length,_,_=profiles[0]
            if all(p[0]==kind and abs(p[1]-w)<1e-5 and abs(p[2]-length)<1e-5 for p in profiles):
                return [Feature(id,name,kind,f(w)+'×'+f(length)+' мм; '+depth,math.hypot(w,length)/2,False,e,note,count=len(profiles),profile=(w,length),provisional=provisional,warning=warning)]
        return [Feature(id,name,'Вырез','Контур не распознан',0,False,e,note,count=0,warning=warning)]
    def verify_drawing(self):
        d,v,frame=self.view_info(self.vn);cur=self.a7.ActiveDocument;check(not cur.ReadOnly,'Чертёж только для чтения')
        check(pathkey(str(cur.PathName))==pathkey(self.drawing) and v==self.vn and frame==self.frame,'Чертёж или вид изменился. Считайте заново.')
        check(tuple(self.read_circles())==self.snapshot,'Окружности изменились. Считайте заново.')
        selected=self.find_view(self.cast(cur,'IKompasDocument2D').ViewsAndLayersManager.Views,self.vn)
        check(self.read_profiles(selected)==self.profiles,'Контуры изменились. Считайте заново.')
        check(self.read_view_bounds(selected)==self.view_bounds,'Габариты вида изменились. Выполните новый анализ.')
        return d
    def rename(self,features):
        check(not self.model.ReadOnly,'Модель только для чтения');check(pathkey(str(self.a7.ActiveDocument.PathName))==pathkey(self.source),'Сделайте исходную M3D текущей');changes=[];seen=set()
        try:
            pending=[]
            for a in features:
                if not a.renameable or a.id in seen:continue
                seen.add(a.id);old=str(a.obj.Name);check(old==a.old,'Имя изменилось: '+old)
                if a.stamp is not None:check(self.cast(a.obj,'IFeature7').UpdateStamp==a.stamp,'Геометрия изменена: выполните обновление названий')
                pending.append((a,old,a.new))
            for a,old,new in pending:
                changes.append((a,old));obj=self.cast(a.obj,'IModelObject');obj.Name=new
                check(obj.Update(),'Не обновлена операция '+a.id);check(str(obj.Name)==new,'Имя не записано: '+a.id)
                ft=self.cast(a.obj,'IFeature7');label=str(optional(ft,'Label',''))
                self.log.append(f'{a.id}: имя записано: {obj.Name}; имя дерева: {label or "не доступно"}')
                if label and new not in label:self.log.append(f'{a.id}: отображаемое имя дерева отличается; проверьте настройки дерева')
            return len(changes)
        except Exception:
            for a,old in reversed(changes):
                try:
                    obj=self.cast(a.obj,'IModelObject');obj.Name=old;obj.Update()
                except Exception:self.log.append('Не восстановлено имя '+old)
            raise
    def system_containers(self):
        self.verify_drawing()
        views=self.cast(self.a7.ActiveDocument,'IKompasDocument2D').ViewsAndLayersManager.Views
        v=self.find_view(views,0)
        sf=ViewFrame(float(v.Scale),float(v.Angle),float(v.X),float(v.Y))
        check(sf==ViewFrame(1,0,0,0),'Нестандартные параметры системного вида')
        return v
    def rollback_objects(self,objects):
        failures=[]
        for obj in reversed(objects):
            try:check(obj.Delete(),'Delete вернул False')
            except Exception as e:failures.append(str(e))
        if failures:
            self.log.extend('Откат объекта: '+e for e in failures)
        return not failures
    def write_marks(self,labels,bx,by,numeric,down,font=None):
        system=self.system_containers();c=self.cast(system,'IDrawingContainer');frame=self.frame
        if font is not None and not numeric:font=replace(font,underline=False)
        texts=[];lines=[]
        check(labels,'Нет элементов для маркировки')
        for mark,m in labels:
            x,y=frame.to_sheet(m.x,m.y);r=max(m.radius,m.feature.radius)*frame.scale
            texts.append((x+r+(font.offset if font else 1.5),y+r+(font.offset if font else 1),mark))
        if numeric:
            dy=-1 if down else 1;L=12/frame.scale;a=2/frame.scale;w=.8/frame.scale
            segs=[(bx,by,bx+L,by),(bx+L,by,bx+L-a,by+w),(bx+L,by,bx+L-a,by-w),(bx,by,bx,by+dy*L),(bx,by+dy*L,bx+w,by+dy*(L-a)),(bx,by+dy*L,bx-w,by+dy*(L-a))]
            for x1,y1,x2,y2 in segs:lines.append((*frame.to_sheet(x1,y1),*frame.to_sheet(x2,y2)))
            for x,y,t in [(bx+L+1/frame.scale,by,'X'),(bx+1/frame.scale,by+dy*(L+3/frame.scale),'Y')]:texts.append((*frame.to_sheet(x,y),t))
        made=[];mark_entries=[]
        drawing_texts=c.DrawingTexts
        try:
            for i,(x,y,t) in enumerate(texts):
                obj=check(drawing_texts.Add(),'API7: не создан текст');made.append(obj)
                obj.X=x;obj.Y=y;obj.Angle=font.angle if font else 0;text=self.cast(obj,'IText');text.Str=native_designation(t)
                if font:
                    check(obj.Update(),'API7: не удалось создать текст.')
                    self.apply_font(self.cast(obj,'IText'),font)
                check(obj.Update(),'API7: не записан текст '+t)
                self.verify_designation(self.cast(obj,'IText'),t)
                if font:self.verify_font(self.cast(obj,'IText'),font)
                if i<len(labels):mark_entries.append((obj,t,float(x),float(y)))
            for x1,y1,x2,y2 in lines:
                obj=check(c.LineSegments.Add(),'API7: не создана ось');made.append(obj)
                obj.X1=x1;obj.Y1=y1;obj.X2=x2;obj.Y2=y2;obj.Style=2
                check(obj.Update(),'API7: не записана ось')
        except Exception as e:
            clean=self.rollback_objects(made)
            raise RuntimeError(f'{e}; '+('созданные объекты удалены' if clean else 'откат неполный: проверьте лист перед повтором')) from e
        self.mark_objects=made;self.mark_entries=mark_entries
        self.log.append(f'Маркировка вида {self.vn}: {len(labels)} обозначений, API7 без переключения вида')
        return made
    def update_mark_font(self,font,numeric):
        # Scope: only the text objects created in this app session.
        self.system_containers()
        entries=getattr(self,'mark_entries',())
        check(entries,'Нет меток этой сессии для обновления')
        if not numeric:font=replace(font,underline=False)
        previous=[]
        for obj,label,x,y in entries:
            check(bool(optional(obj,'Valid',True)),'Метка удалена или недоступна')
            check(abs(float(obj.X)-x)<1e-5 and abs(float(obj.Y)-y)<1e-5,'Положение метки изменено. Обновление отменено.')
            text=self.cast(obj,'IText')
            self.verify_designation(text,label)
            parts=[{n:getattr(part,n) for n in self.font_values(font)} for part in self.text_fonts(text)]
            check(parts,'Нет шрифта метки')
            previous.append((obj,label,float(obj.Angle),parts))
        changed=[]
        try:
            for obj,label,angle,parts in previous:
                changed.append((obj,label,angle,parts))
                self.rebuild_mark_text(obj,label,font.angle)
                self.apply_font(self.cast(obj,'IText'),font)
                check(obj.Update(),'Не обновлена метка '+label)
                text=self.cast(obj,'IText')
                self.verify_designation(text,label);self.verify_font(text,font)
                check(abs(float(obj.Angle)-font.angle)<1e-5,'Не подтверждён угол метки')
        except Exception:
            failures=[]
            for obj,label,angle,parts in reversed(changed):
                try:
                    self.rebuild_mark_text(obj,label,angle)
                    items_=list(self.text_items(self.cast(obj,'IText')))
                    check(len(items_)==len(parts),'Изменилось число частей текста')
                    for item,values in zip(items_,parts):
                        part=self.cast(item,'ITextFont')
                        for name,value in values.items():setattr(part,name,value)
                        check(item.Update(),'Откат шрифта не подтверждён')
                    check(obj.Update(),'Откат метки не подтверждён')
                    rebuilt=self.cast(obj,'IText');self.verify_designation(rebuilt,label)
                    actual=list(self.text_fonts(rebuilt));check(len(actual)==len(parts),'Откат числа частей не подтверждён')
                    for part,values in zip(actual,parts):
                        for name,value in values.items():self.check_font_value(part,name,value)
                except Exception as e:failures.append(str(e))
            if failures:
                self.log.extend(failures)
                raise RuntimeError('Откат шрифта неполный. Проверьте чертёж перед сохранением.')
            raise
        self.log.append(f'Шрифт обновлён у {len(entries)} меток текущей сессии; таблицы не изменены')
        return len(entries)
    def rebuild_mark_text(self,obj,label,angle):
        # Refresh the owned mark's text structure before applying its font.
        # Without rebuilding, v25 may reset unchanged text to the default font
        # on Update/Save; a successful ITextItem.Update alone is not persistent.
        obj.Angle=angle
        text=self.cast(obj,'IText')
        text.Clear()
        text.Str=native_designation(label)
        check(obj.Update(),'Не удалось подготовить текст метки '+label)
        self.verify_designation(self.cast(obj,'IText'),label)
    def verify_designation(self,text,label):
        expected=native_designation(label)
        check(str(text.Str)==expected,'API7: текст не совпадает с заданным '+label)
        if expected!=label:
            # Refuse literal control syntax masquerading as a native lower index.
            parts=list(self.text_items(text))
            check(any(int(optional(p,'ItemType',-1))==9 and str(optional(p,'Str','')).strip()==expected.split('$')[2] for p in parts),
                  'API7: не подтверждён нижний индекс '+label)
    def text_items(self,text):
        for i in range(int(text.Count)):
            line=indexed(text,'TextLine',i)
            for j in range(int(line.Count)):
                yield indexed(line,'TextItem',j)
    def text_fonts(self,text):
        for item in self.text_items(text):
            yield self.cast(item,'ITextFont')
    @staticmethod
    def font_values(font):
        return dict(FontName=font.name,Height=font.height,WidthFactor=font.width,Bold=font.bold,Italic=font.italic,Underline=font.underline)
    def apply_font(self,text,font):
        items_=list(self.text_items(text));check(items_,'API7: нет элементов текста.')
        values=self.font_values(font)
        for item in items_:
            part=self.cast(item,'ITextFont')
            for name,value in values.items():setattr(part,name,value)
            check(item.Update(),'API7: не удалось обновить элемент текста.')
    def verify_font(self,text,font):
        fonts=list(self.text_fonts(text));check(fonts,'API7: не удалось проверить шрифт')
        for part in fonts:
            for name,value in self.font_values(font).items():
                self.check_font_value(part,name,value)
    @staticmethod
    def check_font_value(part,name,value):
        got=getattr(part,name)
        match=abs(float(got)-value)<1e-5 if isinstance(value,(int,float)) and not isinstance(value,bool) else (str(got).casefold()==value.casefold() if isinstance(value,str) else bool(got)==value)
        check(match,f'API7: параметр шрифта {name}: задано {value}, получено {got}')
    def sheet_dimensions(self,sheet):
        fmt=self.cast(sheet.Format,'ISheetFormat')
        code=int(fmt.Format)
        return paper_size(code,bool(fmt.VerticalOrientation) if code!=6 else False,int(optional(fmt,'FormatMultiplicity',1)) if code!=6 else 1,float(optional(fmt,'FormatWidth',0)) if code==6 else 0,float(optional(fmt,'FormatHeight',0)) if code==6 else 0)
    def layout_sheet_widths(self):
        doc=self.cast(self.a7.ActiveDocument,'IKompasDocument')
        sheets=doc.LayoutSheets;check(int(sheets.Count)>0,'В чертеже нет листов оформления')
        widths=[]
        for i in range(int(sheets.Count)):
            sheet=indexed(sheets,'Item',i);w,h=self.sheet_dimensions(sheet);widths.append(w)
        return widths
    def sheet_size(self):
        widths=self.layout_sheet_widths()
        doc=self.cast(self.a7.ActiveDocument,'IKompasDocument');sheets=doc.LayoutSheets
        size=self.sheet_dimensions(indexed(sheets,'Item',0))
        self.log.append(f'Первый лист: {size[0]:g} × {size[1]:g} мм; листов в документе: {len(widths)}')
        return size
    def add_a4_sheet(self):
        doc=self.cast(self.a7.ActiveDocument,'IKompasDocument');sheets=doc.LayoutSheets
        before=int(sheets.Count)
        template=indexed(sheets,'Item',before-1) if before else None
        sheet=check(sheets.Add(),'Не удалось добавить лист оформления')
        # For an existing multi-sheet drawing, reuse the last sheet's layout style.
        # For a one-sheet drawing, KOMPAS uses its configured subsequent-sheet style.
        if template is not None and before>1:
            for prop in ('LayoutLibraryFileName','LayoutStyleNumber'):
                try:
                    value=getattr(template,prop)
                    if value not in (None,'',0):setattr(sheet,prop,value)
                except Exception as e:self.log.append(f'Стиль нового листа {prop}: используется настройка КОМПАС ({e})')
        fmt=self.cast(sheet.Format,'ISheetFormat')
        # ksFormatA4 = 4 in the KOMPAS document-format enumeration.
        fmt.Format=4;fmt.FormatMultiplicity=1;fmt.VerticalOrientation=True
        result=sheet.Update()
        if result is False:raise RuntimeError('КОМПАС не обновил параметры нового листа А4')
        check(int(sheets.Count)==before+1,'После LayoutSheets.Add количество листов не увеличилось')
        w,h=self.sheet_dimensions(sheet)
        check(abs(w-210)<1e-6 and abs(h-297)<1e-6,f'Новый лист имеет размер {w:g}×{h:g}, ожидался А4 книжный')
        self.log.append(f'Добавлен последующий лист А4, номер {int(sheets.Count)}; формат {w:g}×{h:g} мм')
        return sheet
    def ensure_table_layer_number(self,view,name):
        layers=optional(view,'Layers')
        check(layers is not None,'У системного вида нет коллекции слоёв')
        count=int(layers.Count)
        layer=None
        for i in range(count):
            candidate=indexed(layers,'Layer',i)
            if str(optional(candidate,'Name',''))==name:layer=candidate;break
        if layer is None:
            layer=check(layers.Add(),'Не удалось создать слой '+name)
            layer.Name=name
            result=layer.Update()
            if result is False:raise RuntimeError('Не удалось записать имя нового слоя')
            self.log.append('Создан слой: '+name)
        # Resolve the KOMPAS layer number by its official collection accessor.
        for number in range(max(10,int(layers.Count)+5)):
            try:
                candidate=indexed(layers,'LayerByNumber',number)
                if str(optional(candidate,'Name',''))==name:return number
            except Exception:pass
        # Legacy API5 fallback: ksGetLayerNumber accepts the reference of a layer.
        try:
            reference=int(layer.Reference);number=int(self.active5().ksGetLayerNumber(reference))
            if number>=0:return number
        except Exception as e:self.log.append('Получение номера слоя через API5: '+str(e))
        # Some type libraries expose the number directly on the layer object.
        for prop in ('Number','LayerNumber'):
            try:
                number=int(getattr(layer,prop))
                if number>=0:return number
            except Exception:pass
        raise RuntimeError('Слой создан, но API не вернул его номер: '+name)
    def assign_table_layer(self,table,view,name):
        if not name:return False
        try:
            number=self.ensure_table_layer_number(view,name)
            table.LayerNumber=number
            result=table.Update()
            if result is False:raise RuntimeError('IDrawingTable.Update вернул False после назначения слоя')
            actual=int(table.LayerNumber)
            check(actual==number,f'Таблица осталась на слое {actual}, ожидался {number}')
            self.log.append(f'Таблица назначена на слой «{name}», номер {number}')
            return True
        except Exception as e:
            self.log.append('Предупреждение: отдельный слой таблиц не назначен; таблица оставлена на текущем слое. Причина: '+str(e))
            return False
    def object_bounds(self,obj):
        doc=self.cast(self.a7.ActiveDocument,'IKompasDocument2D1')
        result=doc.GetObjectsGabarit(obj)
        if len(result)==5 and isinstance(result[0],bool):ok,*coords=result
        elif len(result)==5 and isinstance(result[-1],bool):*coords,ok=result
        elif len(result)==5 and type(result[-1]) is int and result[-1] in (0,1):*coords,ok=result
        elif len(result)==5 and type(result[0]) is int and result[0] in (0,1):ok,*coords=result
        else:raise RuntimeError('Неизвестный ответ GetObjectsGabarit: '+repr(result))
        check(ok,'Не прочитан габарит объекта');x1,y1,x2,y2=map(float,coords)
        check(all(math.isfinite(x) for x in (x1,y1,x2,y2)) and x2>=x1 and y2>=y1,'Некорректный габарит объекта')
        return x1,y1,x2,y2
    def table_area(self,headers,rows):
        w,h=self.sheet_size();right,top=w-8,h-8;left=23;bottom=65 # standard frame and conservative title-block allowance
        # Additional tables are stacked below the lowest table already created by this session.
        existing=list(getattr(self,'created_tables',[]))
        if existing:
            table_boxes=[self.object_bounds(obj) for obj in existing]
            top=min(b[1] for b in table_boxes)-4
            self.log.append(f'Следующая таблица размещается ниже предыдущей: верхняя граница {top:g} мм')
        if top<=bottom:raise ValueError('Свободного места ниже предыдущей таблицы нет. Увеличьте формат листа или разделите таблицы.')
        views=self.cast(self.a7.ActiveDocument,'IKompasDocument2D').ViewsAndLayersManager.Views
        boxes=[]
        for view in self.collection(views,'View'):
            if int(view.Number)<=0:continue
            try:boxes.append(self.object_bounds(view))
            except Exception as e:self.log.append(f'Габарит вида {view.Number}: {e}');raise RuntimeError('Не удалось проверить свободное место в правом верхнем углу') from e
        for obj in getattr(self,'mark_objects',[]):
            try:boxes.append(self.object_bounds(obj))
            except Exception as e:self.log.append('Габарит обозначения: '+str(e))
        widths,heights,_=table_layout(headers,rows,right-left,top-bottom)
        # Narrow the table if a drawing view intersects the top area.
        for _ in range(len(boxes)+2):
            left=max([23]+[b[2]+4 for b in boxes if b[3]>top-sum(heights)-4 and b[1]<top and b[0]<right])
            neww,newh,wrapped=table_layout(headers,rows,right-left,top-bottom)
            if abs(sum(neww)-sum(widths))<1e-6 and abs(sum(newh)-sum(heights))<1e-6:break
            widths,heights=neww,newh
        return right,top,left,bottom,neww,newh,wrapped,boxes
    def write_table(self,headers,rows,tx=None,ty=None,layer_name=None,area=None):
        system=self.system_containers();c=self.cast(system,'ISymbols2DContainer')
        data=[headers]+rows;check(rows and headers and all(len(r)==len(headers) for r in data),'Некорректная таблица')
        auto=tx is None and ty is None
        check((tx is None)==(ty is None),'Для ручного размещения задайте одновременно X и Y')
        if auto:
            right,top,left,bottom,widths,heights,wrapped,boxes=self.table_area(headers,rows)
            tx,ty=right-sum(widths),top
        else:
            check(math.isfinite(float(tx)) and math.isfinite(float(ty)),'Некорректная позиция таблицы')
            tx,ty=float(tx),float(ty)
            widths,heights,wrapped=table_layout(headers,rows,area[2]-area[0] if area else 1000,area[3]-area[1] if area else 10000)
        made=[]
        try:
            table=check(c.DrawingTables.Add(len(data),len(headers),8,30,2),'API7: не создана таблица');made.append(table)
            table.X=tx;table.Y=ty;table.Angle=0;table.FixedCellsSize=False
            grid=self.cast(table,'ITable')
            for i,row in enumerate(wrapped):
                for j,t in enumerate(row):
                    cell=indexed(grid,'Cell',i,j)
                    fmt=self.cast(cell,'ICellFormat');fmt.ReadOnly=False;fmt.Width=widths[j];fmt.Height=heights[i]
                    self.cast(cell.Text,'IText').Str=native_designation(t) if i>0 and j==0 and headers[0]=='Обозначение' else t
            check(table.Update(),'API7: не записана таблица')
            if layer_name:self.assign_table_layer(table,system,layer_name)
            # Correct the insertion anchor from the actual object gabarit.
            x1,y1,x2,y2=self.object_bounds(table)
            if auto:
                dx=right-x2;dy=top-y2
            else:
                # Manual coordinates mean the desired top-left corner of the table.
                dx=tx-x1;dy=ty-y2
            table.X=float(table.X)+dx;table.Y=float(table.Y)+dy
            check(table.Update(),'API7: не удалось установить положение таблицы')
            x1,y1,x2,y2=self.object_bounds(table)
            if auto:
                check(abs(x2-right)<.2 and abs(y2-top)<.2 and x1>=left-.2 and y1>=bottom-.2,'Таблица не помещается в доступную область листа.')
                check(not any(x1<b[2]+2 and x2>b[0]-2 and y1<b[3]+2 and y2>b[1]-2 for b in boxes),'Таблица пересекает вид. Освободите область размещения.')
                self.log.append(f'Автоматическое положение таблицы: ({x1:g}, {y1:g})–({x2:g}, {y2:g})')
            else:
                check(abs(x1-tx)<.2 and abs(y2-ty)<.2,'Фактическая точка таблицы не совпала с заданной')
                self.log.append(f'Ручное положение таблицы: верхний левый угол X={x1:g}, Y={y2:g} мм')
            if area:
                al,ab,ar,at=area
                check(x1>=al-.1 and y1>=ab-.1 and x2<=ar+.1 and y2<=at+.1,'Фактический габарит таблицы выходит из безопасной области рамки А4')
            for i,row in enumerate(wrapped):
                for j,t in enumerate(row):
                    text=self.cast(indexed(grid,'Cell',i,j).Text,'IText')
                    if i>0 and j==0 and headers[0]=='Обозначение' and native_designation(t)!=t:self.verify_designation(text,t)
                    else:check(' '.join(str(text.Str).split())==' '.join(t.split()),f'Не совпадает содержимое ячейки {i+1}:{j+1}')
        except Exception as e:
            clean=self.rollback_objects(made)
            raise RuntimeError(f'{e}; '+('таблица удалена при ошибке' if clean else 'проверьте лист: откат неполный')) from e
        if not hasattr(self,'created_tables'):self.created_tables=[]
        self.created_tables.append(table)
        self.log.append(f'Штатная таблица API7: {len(rows)} строк; столбцов: {len(headers)}')
        return table
    def sheet_safe_area(self,sheet,offset):
        try:
            result=sheet.GetPlaceInsideFrames()
        except Exception as e:
            self.log.append('Границы рамки API недоступны; стандартные отступы А4 (20/5 мм) с запасом: '+str(e))
            return a4_safe_area(offset)
        if len(result)==5 and isinstance(result[0],bool):ok,left,top,right,bottom=result
        elif len(result)==5 and isinstance(result[-1],bool):left,top,right,bottom,ok=result
        elif len(result)==5 and type(result[0]) is int and result[0] in (0,1):ok,left,top,right,bottom=result
        elif len(result)==5 and type(result[-1]) is int and result[-1] in (0,1):left,top,right,bottom,ok=result
        else:raise RuntimeError('Неизвестный ответ GetPlaceInsideFrames: '+repr(result))
        check(ok,'Не удалось получить область внутри рамки листа')
        return a4_safe_area(offset,(left,bottom,right,top))

    def write_coordinate_pages(self,headers,pages,layer_name=None):
        check(pages,'Нет страниц координатной таблицы')
        self.verify_drawing()
        widths=self.layout_sheet_widths();offset=sum(widths);remaining=[r for page in pages for r in page]
        made=[];sheets=[]
        try:
            while remaining:
                sheet=self.add_a4_sheet();sheets.append(sheet)
                area=self.sheet_safe_area(sheet,offset)
                left,bottom,right,top=area
                # Use exactly the same width/height for pagination and creation.
                rows=[]
                for row in remaining:
                    try:table_layout(headers,rows+[row],right-left,top-bottom)
                    except ValueError:
                        if not rows:raise
                        break
                    rows.append(row)
                self.log.append(f'Лист {len(widths)+len(sheets)}: рамка/безопасная область {area}; строк={len(rows)}')
                table=self.write_table(headers,rows,tx=left,ty=top,layer_name=layer_name,area=area)
                made.append(table);remaining=remaining[len(rows):];offset+=210
        except Exception:
            clean=self.rollback_objects(made)
            if clean:self.created_tables=[o for o in getattr(self,'created_tables',[]) if not any(o is m for m in made)]
            self.log.append(f'Запись координат прервана; добавлено листов {len(sheets)}. '+('Таблицы удалены.' if clean else 'Откат таблиц неполный.')+' Пустые добавленные листы при необходимости удалите вручную.')
            raise
        return made
