"""Add counts to an existing associative diametral dimension."""
import math
import re
from core import spec_key

COUNT_PREFIX = re.compile(r'^\s*\d+\s+\u043e\u0442\u0432\.\s*$', re.IGNORECASE)

def nearby(a,b,tol):
    return abs(a[0]-b[0])<=tol and abs(a[1]-b[1])<=tol

def unique_centres(marks,tol):
    # Spatial bins preserve tolerance-based deduplication without an O(n²) scan.
    bins={}
    n=0
    for m in marks:
        x,y=m.x,m.y
        i,j=math.floor(x/tol),math.floor(y/tol)
        if any(nearby((x,y),p,tol) for di in (-1,0,1) for dj in (-1,0,1) for p in bins.get((i+di,j+dj),())):continue
        bins.setdefault((i,j),[]).append((x,y));n+=1
    return n

METRIC = re.compile(r'^\s*[MМmм]\s*(\d+(?:[.,]\d+)?)(?=$|[\s;×xхXХ-])')

def metric_nominal(feature):
    if not feature.complete or not (feature.thread_enabled is True or 'резьб' in feature.kind.casefold()):
        return None
    match=METRIC.match(feature.size)
    return float(match.group(1).replace(',','.')) if match else None

def matching_radius(m,radius,tol,thread=False):
    radii=(m.radius or m.feature.radius,)+tuple(m.feature.radii)
    if thread:
        nom=metric_nominal(m.feature)
        if nom is not None:radii+=(nom/2,)
    return any(abs(float(r)-radius)<=tol for r in radii if r)

def seed_at(marks,x,y,tol):
    seed=[m for m in marks if nearby((m.x,m.y),(x,y),tol)]
    if len(seed)!=1 or not seed[0].feature.complete:
        raise ValueError('Сначала подтвердите тип выбранного отверстия; центр должен быть однозначным.')
    return seed[0]

def count_matching(marks, circles, ref, radius, tol=1e-4):
    """Count reviewed holes with identical specification and selected observed rim."""
    matches=[c for c in circles if int(c[0])==int(ref)]
    if len(matches)!=1:raise ValueError('Размер не связан с контуром проверенного вида.')
    _,x,y,r,style=matches[0]
    if not math.isfinite(radius) or radius<=0 or abs(float(r)-radius)>tol or int(style)!=1:
        raise ValueError('Размер не связан с соответствующим контуром отверстия.')
    seed=seed_at(marks,x,y,tol)
    if not matching_radius(seed,radius,tol):raise ValueError('Диаметр размера отличается от проверенного контура.')
    key=spec_key(seed.feature)
    hits=[m for m in marks if m.feature.complete and spec_key(m.feature)==key and matching_radius(m,radius,tol)]
    n=unique_centres(hits,tol)
    if not n:raise ValueError('Нет подтверждённых отверстий.')
    return n

def count_metric(marks,circles,x,y,radius,nominal,tol=1e-4):
    """A metric annotation is tied to a confirmed concentric hole, not its outer rim."""
    seed=seed_at(marks,x,y,tol)
    nom=metric_nominal(seed.feature)
    if nom is None or abs(nom-nominal)>tol:
        raise ValueError('Обозначение резьбы не соответствует подтверждённому типу отверстия.')
    if not math.isfinite(radius) or radius<=0 or not matching_radius(seed,radius,tol,True):
        raise ValueError('Геометрия размера не соответствует диаметрам выбранного отверстия.')
    if not any(int(c[4])==1 and nearby((c[1],c[2]),(x,y),tol) for c in circles):
        raise ValueError('Не найден видимый контур подтверждённого центра.')
    key=spec_key(seed.feature)
    return unique_centres((m for m in marks if m.feature.complete and spec_key(m.feature)==key and metric_nominal(m.feature)==nom),tol)

def line_text(k,txt,name):
    try:
        value=getattr(txt,name)
        if isinstance(value,str):return value
        return str(k.cast(value,'ITextLine').Str or '')
    except (AttributeError,TypeError):
        return ''
    except Exception:
        return ''

def metric_dimension(k,txt):
    # Only explicit M/М signs or nominal strings; never infer type from diameter alone.
    sign=line_text(k,txt,'SignText').strip()
    nominal=line_text(k,txt,'NominalText').strip()
    match=METRIC.match(nominal)
    if match:return float(match.group(1).replace(',','.'))
    # ASCON SDK IDimensionText.Sign: 4 is native metric thread; SignText is
    # only arbitrary replacement text and is empty for the standard symbol.
    native_sign=getattr(txt,'Sign',None)
    if sign in ('M','М','m','м') or (not sign and native_sign==4):
        numeric=re.match(r'^\s*(\d+(?:[.,]\d+)?)(?=$|[\s;×xхXХ-])',nominal)
        return float(numeric.group(1).replace(',','.')) if numeric else float(txt.NominalValue)
    return None

def prefix_for(old, count):
    if not isinstance(count,int) or isinstance(count,bool) or count<1:
        raise ValueError('Некорректное количество отверстий.')
    if old.strip() and not COUNT_PREFIX.fullmatch(old):
        raise ValueError('Размер уже содержит пользовательский префикс. Он не изменён.')
    return f'{count} \u043e\u0442\u0432. '

def base_reference(dim):
    obj=dim.BaseObject
    return int(obj.Reference) if obj is not None else None

def contour_by_geometry(circles, x, y, radius, tol=1e-4):
    if not all(math.isfinite(a) for a in (x,y,radius)) or radius<=0:
        raise ValueError('Некорректная геометрия диаметрального размера.')
    matches=[c for c in circles if int(c[4])==1 and abs(c[1]-x)<=tol and abs(c[2]-y)<=tol and abs(c[3]-radius)<=tol]
    if not matches:
        raise ValueError('Не найден контур такого диаметра с данным центром в проверенном виде.')
    if any(abs(c[1]-matches[0][1])>tol/2 or abs(c[2]-matches[0][2])>tol/2 for c in matches):
        raise ValueError('Центр определён неоднозначно. Изменения не внесены.')
    return int(matches[0][0]),float(matches[0][3])

def update_dimension_prefix(k, dim, count, expected_ref, validated_metric=False):
    """Change prefix only and verify automatic nominal and geometry link."""
    from kompas import check
    txt=k.cast(dim,'IDimensionText')
    prefix=k.cast(txt.Prefix,'ITextLine')
    old=str(prefix.Str or '')
    value=prefix_for(old,count)
    auto=bool(txt.AutoNominalValue)
    if not auto and not validated_metric:
        raise ValueError('Автоматическое значение размера выключено. Размер не изменён.')
    nominal=float(txt.NominalValue)
    if not math.isfinite(nominal):
        raise ValueError('Некорректное номинальное значение размера.')
    base=base_reference(dim)
    if base!=expected_ref:
        raise ValueError('Связь размера с геометрией изменилась. Запись отменена.')
    diameter_radius=float(dim.Radius)
    original_text=tuple(line_text(k,txt,n) for n in ('SignText','NominalText','Suffix'))
    original_sign=getattr(txt,'Sign',None)
    if old==value:
        return value
    try:
        prefix.Str=value
        check(dim.Update(),'КОМПАС не подтвердил обновление диаметрального размера.')
        after=k.cast(dim,'IDimensionText')
        if str(k.cast(after.Prefix,'ITextLine').Str or '').strip()!=value.strip():
            raise RuntimeError('Запись префикса не подтверждена.')
        if (bool(after.AutoNominalValue)!=auto or abs(float(after.NominalValue)-nominal)>1e-6
            or getattr(after,'Sign',None)!=original_sign
            or tuple(line_text(k,after,n) for n in ('SignText','NominalText','Suffix'))!=original_text
            or abs(float(dim.Radius)-diameter_radius)>1e-6 or base_reference(dim)!=base):
            raise RuntimeError('Геометрическая связь или автоматический номинал изменились.')
    except Exception:
        try:
            k.cast(k.cast(dim,'IDimensionText').Prefix,'ITextLine').Str=old
            check(dim.Update(),'КОМПАС не подтвердил откат префикса.')
        except Exception as rollback:
            raise RuntimeError('Откат префикса не подтверждён. Проверьте чертёж перед сохранением.') from rollback
        raise
    return value

def apply_selected_count(k, marks):
    from kompas import items
    k.verify_drawing()
    doc=k.a7.ActiveDocument
    manager=k.cast(doc,'IKompasDocument2D1').SelectionManager
    selected=items(manager.SelectedObjects)
    if len(selected)!=1:
        raise ValueError('Выделите один диаметральный размер в КОМПАС-3D.')
    try:
        dim=k.cast(selected[0],'IDiametralDimension')
        base=base_reference(dim)
        radius=float(dim.Radius)
    except Exception as e:
        raise ValueError('Выделите сам диаметральный размер отверстия, не окружность и не текст.') from e
    txt=k.cast(dim,'IDimensionText')
    metric=metric_dimension(k,txt)
    d,v,frame=k.view_info(k.vn)
    owner_view=int(d.ksGetViewNumber(int(dim.Reference)))
    x,y=float(dim.Xc),float(dim.Yc)
    if owner_view==0:
        x,y=frame.from_sheet(x,y);radius/=frame.scale
    elif owner_view!=k.vn:
        raise ValueError('Размер принадлежит другому виду чертежа.')
    if metric is not None:
        count=count_metric(marks,k.snapshot,x,y,radius,metric)
    else:
        if base is not None and any(int(c[0])==base for c in k.snapshot):
            ref=base
        else:
            ref,radius=contour_by_geometry(k.snapshot,x,y,radius)
            nominal=float(txt.NominalValue)
            if not math.isfinite(nominal) or abs(nominal-2*radius)>1e-4:
                raise ValueError('Номинал отличается от диаметра видимого контура.')
            k.log.append('Dimension contour resolved by centre and diameter in reviewed view; no geometry link changes')
        count=count_matching(marks,k.snapshot,ref,radius)
    value=update_dimension_prefix(k,dim,count,base,validated_metric=metric is not None)
    return count,value
