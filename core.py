"""Pure Python geometry and table planner. Units: model mm."""
from dataclasses import dataclass, field, replace
from math import hypot, isfinite
from collections import defaultdict
# ГОСТ Р 2.316-2023, 5.9: 24 разрешённые буквы русского алфавита.
ABC='АБВГДЕЖИКЛМНПРСТУФЦШЩЭЮЯ'
SUBSCRIPT='₀₁₂₃₄₅₆₇₈₉'
_TO_SUB=str.maketrans('0123456789',SUBSCRIPT)
_FROM_SUB=str.maketrans(SUBSCRIPT,'0123456789')
def f(n):
    n=float(n)
    if not isfinite(n): raise ValueError('Некорректное число')
    return ('%.6f'%n).rstrip('0').rstrip('.').replace('.',',') if abs(n)>=.0000005 else '0'
def letter(i):
    """Alphabetic cycles, then a numeric lower index: А…Я, А₁…Я₁, А₂… ."""
    if not isinstance(i,int) or i<0:raise ValueError('Некорректный номер обозначения')
    cycle,pos=divmod(i,len(ABC))
    return ABC[pos]+(str(cycle).translate(_TO_SUB) if cycle else '')

def reserved_letters(raw):
    """Explicit reservations for existing views, sections, other sheets, etc.
    Accept А, А1, А₁ and repeated section names Б-Б. No Latin lookalikes.
    """
    import re
    result=set()
    for token in re.split(r'[\s,;–—-]+',str(raw).strip()):
        if not token:continue
        token=token.upper().translate(_FROM_SUB)
        if not re.fullmatch('['+ABC+'](?:[1-9][0-9]*)?',token):
            raise ValueError('Недопустимое занятое обозначение: '+token+'; используйте разрешённые русские буквы и индексы')
        result.add(token[0]+token[1:].translate(_TO_SUB))
    return result

def next_letters(reserved=()):
    occupied=reserved_letters(reserved) if isinstance(reserved,str) else reserved_letters(' '.join(reserved))
    i=0
    while True:
        a=letter(i);i+=1
        if a not in occupied:yield a

def native_designation(label):
    """UI/CSV Unicode lower digits -> editable KOMPAS IText.Str lower index.
    SDK format for upper/lower indices is $upper$lower$ (upper empty here).
    """
    import re
    label=str(label)
    if re.fullmatch('['+ABC+']['+SUBSCRIPT[1:]+']['+SUBSCRIPT+']*',label):
        return label[0]+'$$'+label[1:].translate(_FROM_SUB)+'$'
    return label

@dataclass
class Feature:
    id: str
    old: str
    kind: str
    size: str
    radius: float=0
    complete: bool=True
    obj: object=field(default=None,repr=False,compare=False)
    note: str=''
    count: int=1
    profile: tuple=()
    provisional: bool=False
    warning: str=''
    thread_enabled: bool | None=None
    radii: tuple=()
    number: int=0
    instance: bool=False
    stamp: object=None
    metric_unknown: bool=False
    force_name: bool=False
    review_status: str='Не проверено'
    review_note: str=''
    skip_rename: bool=False
    standard: str=''  # human-readable standard, separate from notes
    @property
    def new(self):
        import re
        size=self.size.replace('; сквоз.', ', сквозное')
        base=self.kind if self.kind.lower().startswith(('паз','прямоугольный вырез','вырез')) else 'Отверстие'
        return (f'№{self.number:03d} ' if self.number else '')+base+' '+size

    @property
    def renameable(self):
        return self.complete and not self.instance and not self.skip_rename and self.obj is not None and (self.force_name or managed_name(self.old)) and self.old!=self.new


@dataclass
class Mark:
    feature: Feature
    x: float
    y: float
    note: str=''
    radius: float=0

def plan(marks,numeric,bx=0,by=0,down=True,reserved=(),position=None):
    if not marks: raise ValueError('Нет подтверждённых элементов')
    def order(m):
        x,y=position(m.x,m.y) if position else (m.x,m.y)
        return (-round(y,6),round(x,6),m.feature.id)
    sorted_marks=sorted(marks,key=order)
    seen=set()
    for m in sorted_marks:
        if not m.feature.complete:raise ValueError('Не подтверждены параметры: '+m.feature.old)
        k=(round(m.x,6),round(m.y,6))
        if k in seen:raise ValueError('Два элемента в одной точке: уточните выбор поверхности')
        seen.add(k)
        f(m.x);f(m.y)
    labels=[];rows=[]
    if numeric:
        headers=['Номер','Тип','Размеры, мм','X, мм','Y, мм','Примечание']
        for i,m in enumerate(sorted_marks,1):
            labels.append((str(i),m));rows.append([str(i),m.feature.kind,m.feature.size,f(m.x-bx),f((m.y-by)*(-1 if down else 1)),'; '.join(v for v in (m.feature.note,m.note) if v)])
    else:
        headers=['Обозначение','Кол.','Тип','Размеры, мм','Примечание']
        groups=defaultdict(list)
        for m in sorted_marks:groups[spec_key(m.feature,m.note)].append(m)
        available=next_letters(reserved)
        names={}
        for k,ms in groups.items():
            a=next(available);names[k]=a;rows.append([a,str(len(ms)),k[0],k[1],'; '.join(v for v in k[2:] if v)])
        labels=[(names[spec_key(m.feature,m.note)],m) for m in sorted_marks]
    return headers,rows,labels

def slot(arcs,lines,tol=1e-5):
    """Strict capsule: 2 semicircles and 2 tangent parallel segments. Arc=(cx,cy,r,x1,y1,x2,y2,xmid,ymid)."""
    if len(arcs)!=2 or len(lines)!=2:return None
    a,b=arcs;r=a[2];dist=hypot(a[0]-b[0],a[1]-b[1]);
    if r<=tol or dist<=tol or abs(r-b[2])>tol:return None
    def near(p,q):return hypot(p[0]-q[0],p[1]-q[1])<=tol
    u=((b[0]-a[0])/dist,(b[1]-a[1])/dist)
    for j,c in enumerate((a,b)):
        p,q=c[3:5],c[5:7];mid=c[7:9]
        if not near(((p[0]+q[0])/2,(p[1]+q[1])/2),c[:2]):return None
        if abs(hypot(p[0]-c[0],p[1]-c[1])-r)>tol:return None
        if abs((p[0]-c[0])*u[0]+(p[1]-c[1])*u[1])>tol:return None
        sign=-1 if j==0 else 1
        if not near(mid,(c[0]+sign*r*u[0],c[1]+sign*r*u[1])):return None
    ends=[a[3:5],a[5:7],b[3:5],b[5:7]];used=set()
    for p,q in lines:
        pairs=[(i,j) for i in range(4) for j in range(4) if (i<2)!=(j<2) and near(p,ends[i]) and near(q,ends[j])]
        if len(pairs)!=1:return None
        i,j=pairs[0]
        if i in used or j in used or abs(hypot(p[0]-q[0],p[1]-q[1])-dist)>tol:return None
        used.update((i,j))
    return 2*r,dist+2*r,(a[0]+b[0])/2,(a[1]+b[1])/2

# Selection and counting use actual distinct centres, not the number of operations.
def spec_key(feature, note=''):
    return (feature.kind.strip(),feature.size.strip(),'; '.join(dict.fromkeys(v for v in (feature.note.strip(),feature.standard.strip() if feature.standard.strip() not in feature.note else '') if v)),note.strip())

def model_summary(features):
    groups=defaultdict(list)
    for a in features:
        if a.complete:groups[spec_key(a)].append(a)
    return [(k,len(v)) for k,v in sorted(groups.items())]


def apply_feature_review(feature, status, remark='', verified=False):
    """Apply an explicit engineer review to one model feature."""
    allowed={'Проверено','Требует уточнения','Не переименовывать'}
    if status not in allowed:raise ValueError('Неизвестный статус проверки: '+str(status))
    if status=='Проверено' and not verified:
        raise ValueError('Для статуса «Проверено» необходимо явно подтвердить проверку типа, размеров и имени')
    feature.review_status=status
    feature.review_note=str(remark or '').strip()
    if status=='Проверено':
        feature.complete=True;feature.provisional=False;feature.skip_rename=False
    elif status=='Требует уточнения':
        feature.complete=False;feature.provisional=False;feature.skip_rename=False
    elif status=='Не переименовывать':
        feature.skip_rename=True
    return feature

def circle_candidates(circles,features,marks=(),tol=1e-4,include_provisional=False, associations=None):
    """Match observed rims, not just outer diameter. Model edge links take priority."""
    if tol<=0:raise ValueError('Допуск должен быть положительным')
    groups={};associations=associations or {}
    for ref,x,y,r,style in circles:
        if style!=1 or r<=0 or not all(isfinite(v) for v in (x,y,r)):continue
        groups.setdefault((round(x,6),round(y,6)),[]).append((ref,x,y,r,style))
    out=[]
    eligible=[a for a in features if a.radius>0 and 'паз' not in a.kind.lower() and 'вырез' not in a.kind.lower()]
    by_id=defaultdict(list)
    specs={}
    for i,a in enumerate(eligible):
        by_id[a.id].append((i,a));specs[id(a)]=spec_key(a)
    occupied=defaultdict(list)
    for m in marks:occupied[(round(m.x*1e6),round(m.y*1e6))].append(m)
    for (x,y),cs in sorted(groups.items(),key=lambda z:(-z[0][1],z[0][0])):
        ix,iy=round(x*1e6),round(y*1e6)
        if any(abs(x-m.x)<=1e-6 and abs(y-m.y)<=1e-6 for dx in (-2,-1,0,1,2) for dy in (-2,-1,0,1,2) for m in occupied.get((ix+dx,iy+dy),())):continue
        outer=max(c[3] for c in cs); observed=[c[3] for c in cs]
        linked={fid for c in cs for fid in associations.get(c[0],())}
        pool=[a for _,a in sorted((pair for fid in linked for pair in by_id.get(fid,())),key=lambda p:p[0])] if linked else eligible
        possible={}
        for a in pool:
            radii=a.radii or (a.radius,)
            if linked or (all(any(abs(r-q)<=tol for q in radii) for r in observed) if a.radii else abs(a.radius-outer)<=tol):
                possible.setdefault(specs[id(a)],a)
        if len(possible)==1:
            a=next(iter(possible.values()))
            if a.complete or (include_provisional and a.provisional):out.append((a,x,y,outer))
    return out

def parse_centres(text):
    result=[]
    for i,line in enumerate(text.splitlines(),1):
        if not line.strip():continue
        try:
            a,b=line.split(';');x=float(a.replace(',','.'));y=float(b.replace(',','.'));f(x);f(y)
        except (ValueError,TypeError):raise ValueError(f'Строка {i}: ожидается X;Y') from None
        result.append((x,y))
    if not result:raise ValueError('Введите хотя бы один центр')
    return result

def merge_marks(existing,new):
    result=list(existing);seen={(round(m.x,6),round(m.y,6)) for m in existing}
    for m in new:
        f(m.x);f(m.y)
        if not m.feature.complete:raise ValueError('Не подтверждены параметры: '+m.feature.old)
        k=(round(m.x,6),round(m.y,6))
        if k in seen:raise ValueError('Повтор центра: '+f(m.x)+'; '+f(m.y))
        seen.add(k);result.append(m)
    return result

def rectangle(lines,tol=1e-5):
    """Four connected, nondegenerate, perpendicular-edged segments."""
    if len(lines)!=4:return None
    pts=[];edges=[]
    for p,q in lines:
        idx=[]
        for v in (p,q):
            match=next((i for i,w in enumerate(pts) if hypot(v[0]-w[0],v[1]-w[1])<=tol),None)
            if match is None:match=len(pts);pts.append(v)
            idx.append(match)
        if idx[0]==idx[1]:return None
        edges.append(tuple(idx))
    if len(pts)!=4 or len({frozenset(e) for e in edges})!=4:return None
    adj={i:[] for i in range(4)}
    for a,b in edges:adj[a].append(b);adj[b].append(a)
    if any(len(v)!=2 for v in adj.values()):return None
    for i,(a,b) in adj.items():
        u=(pts[a][0]-pts[i][0],pts[a][1]-pts[i][1]);v=(pts[b][0]-pts[i][0],pts[b][1]-pts[i][1]);lu=hypot(*u);lv=hypot(*v)
        if lu<=tol or lv<=tol or abs(u[0]*v[0]+u[1]*v[1])>tol*max(lu,lv):return None
    a,b=adj[0];dims=sorted(hypot(pts[j][0]-pts[0][0],pts[j][1]-pts[0][1]) for j in (a,b))
    return tuple(dims)


# ГОСТ 6357-81, table 2: nominal outside diameter and pitch in mm.
# Only exact catalogue pairs (within rounding tolerance) are designated G.
PIPE_6357 = (
    ('1/16',7.723,.907),('1/8',9.728,.907),('1/4',13.157,1.337),
    ('3/8',16.662,1.337),('1/2',20.955,1.814),('5/8',22.911,1.814),
    ('3/4',26.441,1.814),('7/8',30.201,1.814),('1',33.249,2.309),
    ('1 1/8',37.897,2.309),('1 1/4',41.910,2.309),('1 3/8',44.323,2.309),
    ('1 1/2',47.803,2.309),('1 3/4',53.746,2.309),('2',59.614,2.309),
    ('2 1/4',65.710,2.309),('2 1/2',75.184,2.309),('2 3/4',81.534,2.309),
    ('3',87.884,2.309),('3 1/4',93.980,2.309),('3 1/2',100.330,2.309),
    ('3 3/4',106.680,2.309),('4',113.030,2.309),('4 1/2',125.730,2.309),
    ('5',138.430,2.309),('5 1/2',151.130,2.309),('6',163.830,2.309),
)

def pipe_designation(nom,pitch,standard):
    from thread_standards import family, designation
    if family(standard)!='pipe':return ''
    return designation(nom,pitch,standard,pipe_sizes=PIPE_6357)[0]


def resolve_thread_designation(nom,pitch,standard,native=''):
    from thread_standards import designation
    return designation(nom,pitch,standard,native,PIPE_6357)


def review_pending(marks,candidates,excluded):
    """Unique unassigned centres and incomplete assigned specs (not all contours)."""
    key=lambda x,y:(round(x,6),round(y,6))
    mapped={key(m.x,m.y):m for m in marks}
    missing={key(c[1],c[2]) for c in candidates if key(c[1],c[2]) not in mapped and key(c[1],c[2]) not in excluded}
    pending={id(m.feature):m.feature for m in marks if not m.feature.complete}
    return missing,pending


def replace_model_assignments(marks,assignments):
    """Replace assigned centre instead of appending duplicates on repeated review."""
    key=lambda m:(round(m.x,6),round(m.y,6))
    result={key(m):m for m in marks}
    for m in assignments:
        f(m.x);f(m.y);result[key(m)]=m
    return list(result.values())


def thread_size(nom, pitch, standard, length, left=False, auto=False, tolerance="", native_designation=''):
    """Use KOMPAS designation when available; otherwise a conservative standard fallback."""
    import re
    name,_=resolve_thread_designation(nom,pitch,standard,native_designation)
    name=name or ('Резьба '+f(nom)+'×'+f(pitch))
    if left and not re.search(r'\bLH\b',name,re.I):name+=' LH'
    if tolerance and tolerance.casefold() not in name.casefold():name+='-'+tolerance
    return name+'; '+('L резьбы по геометрии' if auto else 'L резьбы='+f(length)+' мм')


def is_metric(standard):
    from thread_standards import family
    return family(standard)=='metric'


def thread_standard_description(standard):
    """Return a human-readable thread-standard note, never an internal file token."""
    import re
    raw=str(standard or '').strip()
    low=raw.casefold()
    from thread_standards import family, standard_refs
    fam=family(raw)
    refs=standard_refs(raw)
    gost24705=next((v for v in refs if v.startswith('ГОСТ 24705')), '')
    if gost24705 and fam=='metric':
        step='с крупным шагом' if re.search(r'coarse|крупн',low) else 'с мелким шагом' if re.search(r'fine|мелк',low) else ''
        if step:
            rest=[v for v in refs if v!=gost24705]
            return f'Метрическая резьба {step} {gost24705}'+(' ('+'; '.join(rest)+')' if rest else '')
    if fam in ('metric','pipe','buttress','trapezoid','bsw','bsf','whitworth') and refs:
        # Prefer actual catalogue description, not internal filenames or a different standard.
        for part in reversed([x.strip() for x in raw.split('|') if x.strip()]):
            part=re.sub(r'^Стандарт\s*:\s*','',part,flags=re.I).strip()
            if re.match(r'^(?:cil|std|thread)\d*[_ -]|^[a-z]+\d+_',part,re.I):continue
            if re.search(r'резьб|thread',part,re.I) and standard_refs(part):
                # Preserve readable model wording but include any other actually read reference.
                rest=[v for v in refs if v not in standard_refs(part)]
                return part+(' ('+'; '.join(rest)+')' if rest else '')
        names={'metric':'Метрическая резьба','pipe':'Трубная цилиндрическая резьба','buttress':'Упорная резьба','trapezoid':'Трапецеидальная резьба','bsw':'Резьба Whitworth BSW','bsf':'Резьба Whitworth BSF','whitworth':'Резьба Whitworth (серия не определена)'}
        return names[fam]+' '+', '.join(refs)
    # Preserve the readable model standard when it also contains an ISO reference.
    parts=[x.strip() for x in raw.split('|') if x.strip()]
    for part in reversed(parts):
        if 'ГОСТ' in part.upper() and re.search(r'[А-Яа-яЁё]',part) and not re.search(r'^(?:cil|std|thread)[0-9_ -]*',part,re.I):
            return re.sub(r'^Стандарт\s*:\s*','',part,flags=re.I).strip()
    # Keep explicit standard designations rather than internal filenames.
    match=re.search(r'\b(?:ISO|DIN|ANSI|ASME|BS|JIS)\s*[A-Z]*\s*\d+(?:[.\-:]\d+)*',raw,re.I)
    if match:return re.sub(r'\s+',' ',match.group(0)).upper()
    # Prefer an explicit readable description after a delimiter.
    parts=[x.strip() for x in raw.split('|') if x.strip()]
    for part in reversed(parts):
        if re.search(r'[А-Яа-яЁё]',part) and not re.search(r'^(?:cil|std|thread)[0-9_ -]*',part,re.I):
            part=re.sub(r'^Стандарт\s*:\s*','',part,flags=re.I).strip()
            return part
    if re.search(r'\b(?:NPT|BSP|UNC|UNF)\b',raw,re.I):
        code=re.search(r'\b(?:NPT|BSP|UNC|UNF)\b',raw,re.I).group(0).upper()
        return {'NPT':'Трубная коническая резьба NPT','BSP':'Трубная резьба BSP','UNC':'Дюймовая резьба UNC','UNF':'Дюймовая резьба UNF'}[code]
    if 'ГОСТ' in raw.upper():
        m=re.search(r'ГОСТ\s*[0-9.\-]+',raw,re.I)
        if m:return 'Стандарт резьбы '+m.group(0).upper()
    return 'Стандарт резьбы не определён'


def table_to_tsv(headers, rows):
    """Serialize a visible table as clipboard-friendly tab-separated text."""
    data=[list(map(str,headers))]+[list(map(str,row)) for row in rows]
    if not data:return ''
    width=len(data[0])
    if any(len(row)!=width for row in data):raise ValueError('Строки таблицы имеют разное число столбцов')
    return '\n'.join('\t'.join(cell.replace('\r',' ').replace('\n',' ') for cell in row) for row in data)


def coordinate_table(labels, bounds):
    """One row per marked hole. Bounds=(min_x,min_y,max_x,max_y) in view CS.
    Origin is the upper-left of the view geometry; X grows right, Y grows down.
    """
    if not labels: raise ValueError('Нет маркированных отверстий для таблицы координат')
    if bounds is None or len(bounds)!=4: raise ValueError('Не определены габариты геометрии вида')
    left,bottom,right,top=map(float,bounds)
    if not all(isfinite(v) for v in (left,bottom,right,top)) or right<left or top<bottom:
        raise ValueError('Некорректные габариты вида')
    headers=['Обозначение','Наименование','X, мм','Y, мм','Стандарт']
    rows=[]
    for designation,mark in labels:
        x=mark.x-left; y=top-mark.y
        if abs(x)<0.0000005:x=0.0
        if abs(y)<0.0000005:y=0.0
        if x < -1e-5 or y < -1e-5:
            raise ValueError('Центр отверстия находится за границами габарита вида')
        if x>right-left+1e-5 or y>top-bottom+1e-5:raise ValueError('Центр отверстия за габаритом вида')
        rows.append([str(designation),str(mark.feature.size),f(max(0,x)),f(max(0,y)),feature_standard(mark.feature)])
    return headers,rows

def managed_name(name):
    import re
    if default_name(name):return True
    # Recognise names generated by earlier HoleTable versions, including [H47].
    return bool(re.fullmatch(r'№\d+ (?:Отверстие|Паз|Прямоугольный вырез|Вырез) .+',name.strip(),re.I) or
        re.fullmatch(r'(?:Отверстие|Резьбовое|Сквозное|Глухое|С цековкой|С зенковкой|Паз|Вырез|Прямоугольный вырез) .+ \[[HE]\d+\]',name.strip(),re.I) or
        re.fullmatch(r'(?:Отверстие|Резьбовое|Сквозное|Глухое|С цековкой|С зенковкой|Паз|Прямоугольный вырез|Вырез) (?:Ø|М\d|M\d|Резьба |\d+[,.\d]*×).+(?:сквозное|сквоз\.|глухое|h=|L резьбы|цек\.|зенк\.|мм).*',name.strip(),re.I))

@dataclass(frozen=True)
class MarkFont:
    name: str='GOST type A'
    height: float=3.5
    width: float=1.0
    bold: bool=False
    italic: bool=True
    underline: bool=False
    angle: float=0.0
    offset: float=1.5
    def __post_init__(self):
        if not self.name.strip() or not all(isfinite(v) for v in (self.height,self.width,self.angle,self.offset)) or not (0.5<=self.height<=30 and .2<=self.width<=3 and 0<=self.offset<=50 and -360<=self.angle<=360):
            raise ValueError('Проверьте параметры шрифта: высота 0,5–30 мм, сужение 0,2–3, отступ 0–50 мм, угол ±360°')

def eskd_mark_font(font=None,dimension_height=3.5):
    """5.10: use twice the dimension-number height (user-supplied mm)."""
    height=float(dimension_height)
    if not isfinite(height) or not .25<=height<=15:
        raise ValueError('Укажите высоту размерных чисел от 0,25 до 15 мм')
    return replace(font or MarkFont(),height=2*height,underline=False)

def default_name(name):
    import re
    return bool(re.fullmatch(r'(?:отверстие(?: простое)?|элемент выдавливания|вырезать выдавливанием|вырез)(?:\s*[:№]?\s*\d+)?',name.strip(),re.I))

def centre_groups(circles):
    groups={}
    for ref,x,y,r,style in circles:
        if style!=1 or r<=0 or not all(isfinite(v) for v in (x,y,r)):continue
        key=(round(x,6),round(y,6))
        if key not in groups or groups[key][3]<r:groups[key]=(ref,x,y,r,style)
    return sorted(groups.values(),key=lambda c:(-c[2],c[1]))

def closed_profiles(arcs,lines,tol=1e-5):
    """Connected independent loops; recognise only exact capsules or rectangles.
    Returns kind, width, length, cx, cy. No inference of whether a loop is a hole.
    """
    edges=[('a',a,tuple(a[3:5]),tuple(a[5:7])) for a in arcs]+[('l',l,tuple(l[0]),tuple(l[1])) for l in lines]
    buckets=defaultdict(list)
    def key(p):return (round(p[0]/tol),round(p[1]/tol))
    for i,(_,_,p,q) in enumerate(edges):
        buckets[key(p)].append(i);buckets[key(q)].append(i)
    seen=set();out=[]
    for i in range(len(edges)):
        if i in seen:continue
        todo=[i];group=[];seen.add(i)
        while todo:
            j=todo.pop();group.append(j)
            for p in edges[j][2:]:
                k=key(p)
                for dx in (-1,0,1):
                    for dy in (-1,0,1):
                        for n in buckets.get((k[0]+dx,k[1]+dy),()):
                            if n not in seen and any(hypot(p[0]-q[0],p[1]-q[1])<=tol for q in edges[n][2:]):seen.add(n);todo.append(n)
        a=[edges[j][1] for j in group if edges[j][0]=='a'];l=[edges[j][1] for j in group if edges[j][0]=='l']
        # Endpoint order in an arc or segment is not required to agree with traversal order.
        ss=slot(a,l,tol) if len(a)==2 else None
        if ss:out.append(('Паз',*ss));continue
        rr=rectangle(l,tol) if not a else None
        if rr:
            pts=[p for seg in l for p in seg];out.append(('Прямоугольный вырез',*rr,sum(p[0] for p in pts)/len(pts),sum(p[1] for p in pts)/len(pts)))
    return out

def profile_candidates(profiles,features,marks=(),tol=1e-4,include_provisional=False):
    """Only exact recognised outline and unique confirmed specification."""
    out=[]
    occupied={(round(m.x,6),round(m.y,6)) for m in marks}
    for kind,w,l,x,y in profiles:
        if (round(x,6),round(y,6)) in occupied:continue
        options={spec_key(a):a for a in features if a.profile and a.kind==kind and abs(a.profile[0]-w)<=tol and abs(a.profile[1]-l)<=tol}
        if len(options)==1:
            a=next(iter(options.values()))
            if a.complete or (include_provisional and a.provisional):out.append(Mark(a,x,y,radius=a.radius));occupied.add((round(x,6),round(y,6)))
    return out


def paper_size(code, vertical, multiplicity=1, custom_width=0, custom_height=0):
    sizes={0:(841,1189),1:(594,841),2:(420,594),3:(297,420),4:(210,297),5:(148,210)}
    if code==6:w,h=float(custom_width),float(custom_height)
    else:
        if code not in sizes or not 1<=multiplicity<=20:raise ValueError('Неизвестный формат листа')
        w,h=sizes[code];w*=multiplicity
        if (w<h)!=bool(vertical):w,h=h,w
    if not all(isfinite(v) and v>30 for v in (w,h)):raise ValueError('Некорректный формат листа')
    return w,h

def table_layout(headers,rows,max_width,max_height):
    import textwrap
    data=[headers]+rows
    # Compact widths preserve the parameter column, rather than a fixed 250 mm table.
    preferred={'Обозначение':25,'Кол.':14,'Тип':33,'Размеры, мм':67,'Примечание':41,'Номер':18,'X, мм':21,'Y, мм':21,'Размер отверстия':58,'Координаты отверстия в СК вида, мм':76,'Наименование':67,'Стандарт':48}
    minima={'Обозначение':18,'Кол.':12,'Тип':24,'Размеры, мм':40,'Примечание':25,'Номер':14,'X, мм':16,'Y, мм':16,'Размер отверстия':42,'Координаты отверстия в СК вида, мм':55,'Наименование':45,'Стандарт':30}
    widths=[preferred.get(h,30) for h in headers];mins=[minima.get(h,16) for h in headers]
    if max_width<sum(mins):raise ValueError('В правом верхнем углу недостаточно ширины для таблицы. Переместите вид или увеличьте формат листа.')
    if sum(widths)>max_width:
        k=(max_width-sum(mins))/(sum(widths)-sum(mins));widths=[m+(w-m)*k for m,w in zip(mins,widths)]
    wrapped=[[textwrap.fill(str(t),width=max(5,int((widths[j]-4)/1.9)),break_long_words=True,break_on_hyphens=False) for j,t in enumerate(row)] for row in data]
    heights=[max(8,4.8*max(t.count('\n')+1 for t in row)+3) for row in wrapped]
    if sum(heights)>max_height:raise ValueError('Таблица не помещается по высоте. Увеличьте формат листа или разделите оформление.')
    return widths,heights,wrapped

def paginate_table_rows(headers, rows, max_width, max_height):
    """Split rows into pages while repeating the header on each table.

    Width and height are physical millimetres. A single row that cannot fit
    raises ValueError instead of silently creating an oversized page.
    """
    headers=list(map(str,headers));rows=[list(map(str,r)) for r in rows]
    if not headers or not rows:raise ValueError('Нет строк для разбиения таблицы')
    if any(len(r)!=len(headers) for r in rows):raise ValueError('Количество ячеек в строке не совпадает с заголовком')
    pages=[];current=[]
    for row in rows:
        trial=current+[row]
        try:
            table_layout(headers,trial,max_width,max_height)
            current=trial
        except ValueError:
            if not current:raise
            pages.append(current);current=[row]
            table_layout(headers,current,max_width,max_height)
    if current:pages.append(current)
    return pages

def appended_sheet_offsets(existing_widths, new_sheet_width, count):
    """X origins for new sheets placed tightly to the right of existing sheets."""
    widths=[float(w) for w in existing_widths]
    if any(not isfinite(w) or w<=0 for w in widths):raise ValueError('Некорректная ширина существующего листа')
    new_sheet_width=float(new_sheet_width);count=int(count)
    if not isfinite(new_sheet_width) or new_sheet_width<=0 or count<0:
        raise ValueError('Некорректные параметры новых листов')
    origin=sum(widths)
    return [origin+i*new_sheet_width for i in range(count)]



def feature_standard(feature):
    """Use actual model/confirmed standard; never assign a default GOST to a plain hole."""
    import re
    if feature.standard.strip():return feature.standard.strip()
    if feature.thread_enabled is True or 'резьб' in feature.kind.casefold():
        if re.search(r'ГОСТ|\b(?:ISO|DIN|ANSI|ASME|BS|JIS|NPT|BSP|UNC|UNF)\b',feature.note,re.I):
            return thread_standard_description(feature.note.split('; автоматическая длина')[0])
        return 'Не определён'
    # Non-threaded holes may have an explicit standard in the model note.
    match=re.search(r'(?:ГОСТ(?: Р)?|ISO|DIN|ANSI|ASME|BS|JIS)\s*[A-ZА-Я]*\s*\d+(?:[.\-:]\d+)*',feature.note,re.I)
    return match.group(0) if match else '—'


def model_options_for_centre(candidate,circles,profiles,features,associations,tol=1e-4):
    """Return model specs for a centre. Prefer actual links, retain ambiguity.
    A partial radius match is a proposal only, not proof of hole identity.
    """
    _,x,y,r,_=candidate
    cs=[c for c in circles if c[4]==1 and abs(c[1]-x)<=1e-6 and abs(c[2]-y)<=1e-6]
    linked={fid for c in cs for fid in associations.get(c[0],())}
    active=[a for a in features if (a.complete or a.provisional or (a.radius>0 and 'не прочитана' not in a.size.casefold() and 'не прочитаны' not in a.size.casefold())) and 'Исключено из расчёта' not in a.warning]
    if linked:
        pool=[a for a in active if a.id in linked]
        reason='Ассоциативная связь'
        if not pool:return [],'Связь найдена, параметры модели не прочитаны'
    else:
        ps=[p for p in profiles if abs(p[3]-x)<=1e-6 and abs(p[4]-y)<=1e-6]
        pool=[a for a in active if a.profile and any(a.kind==p[0] and abs(a.profile[0]-p[1])<=tol and abs(a.profile[1]-p[2])<=tol for p in ps)]
        # For circle centres include circular cut profiles only when represented by radius.
        if cs:
            observed=[c[3] for c in cs]
            eligible=[a for a in active if a.radius>0 and not a.profile and 'паз' not in a.kind.casefold()]
            exact=[a for a in eligible if all(any(abs(q-v)<=tol for v in (a.radii or (a.radius,))) for q in observed)]
            partial=[a for a in eligible if any(abs(q-v)<=tol for q in observed for v in (a.radii or (a.radius,)))]
            # Keep competing partial matches if not resolved by association.
            pool+=partial
            reason='Совпадение диаметров; требуется проверка' if exact else 'Частичное совпадение диаметров; требуется проверка'
        else:reason='Совпадение контура; требуется проверка'
    unique={}
    for a in pool:unique.setdefault((spec_key(a),feature_standard(a)),a)
    return list(unique.values()),reason


# Safe area of a portrait A4 continuation sheet (standard 20/5 mm frame,
# 3 mm clearance, and reserved title-block zone). Coordinates in local paper mm.
A4_COORD_AREA=(23.0,65.0,202.0,289.0)

def a4_safe_area(offset,frame=None):
    left,bottom,right,top=A4_COORD_AREA
    if frame is not None:
        fl,fb,fr,ft=map(float,frame)
        if not all(isfinite(v) for v in (fl,fb,fr,ft)) or fl>=fr or fb>=ft:raise ValueError('Некорректная рамка листа')
        # COM versions may return either sheet-local or document coordinates.
        if not (0<=fl<fr<=210.01) and offset<=fl<fr<=offset+210.01:fl-=offset;fr-=offset
        if not (0<=fl<fr<=210.01 and 0<=fb<ft<=297.01):raise ValueError('Границы рамки вне листа А4')
        left=max(left,fl+3);bottom=max(bottom,fb+3);right=min(right,fr-3);top=min(top,ft-3)
    if left>=right or bottom>=top:raise ValueError('Нет свободной области внутри рамки А4')
    return offset+left,bottom,offset+right,top
