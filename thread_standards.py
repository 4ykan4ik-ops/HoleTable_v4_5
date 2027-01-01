"""Thread designation fallback for KOMPAS v25; native Designation takes precedence.
No changes to CAD geometry. Dimensions in mm; Whitworth nominal sizes in inches.
The fallback is not a full dimensional/tolerance certification of a standard.
"""
import re
from fractions import Fraction
from math import isfinite

# Identifier aliases also match file tokens such as cil0_24705-2004.
_CODES = {
    'metric': (r'(?<!\d)24705(?!\d)', r'(?<!\d)8724(?!\d)', r'(?<!\d)9150(?!\d)', r'\bISO\s*724(?!\d)', r'\bDIN\s*13(?!\d)', r'\bBS\s*3643(?!\d)', r'\bB\s*1\s*\.\s*13\s*M\b'),
    'pipe': (r'(?<!\d)6357(?!\d)', r'\bISO\s*228(?!\d)', r'\bDIN\s*259(?!\d)'),
    'buttress': (r'(?<!\d)10177(?!\d)', r'\bDIN\s*513(?!\d)'),
    'trapezoid': (r'(?<!\d)24737(?!\d)', r'\bISO\s*2904(?!\d)'),
}

def normalized(raw):
    s=str(raw or '').replace('_',' ').upper()
    return re.sub(r'(?<![A-ZА-Я0-9])(\d{2})\s+(\d{3})(?!\d)', r'\1\2', s)

def whitworth_series(raw):
    s=normalized(raw)
    fine=bool(re.search(r'\bBSF\b|\bBRITISH STANDARD FINE\b|WHITWORTH\s+FINE|(?:ВИТВОРТ|УИТВОРТ|WHITWORTH)[^|]*МЕЛК',s))
    coarse=bool(re.search(r'\bBSW\b|\bBRITISH STANDARD WHITWORTH\b|WHITWORTH\s+COARSE|(?:ВИТВОРТ|УИТВОРТ|WHITWORTH)[^|]*КРУПН',s))
    if fine and coarse:return ''
    return 'BSF' if fine else 'BSW' if coarse else ''

def family(raw):
    s=normalized(raw)
    # Conical or unrelated thread standards are not cylindrical substitutes.
    if re.search(r'\b(?:NPTF?|BSPT|UNC|UNF|UNEF|ACME)\b|КОНИЧЕСК|\bTAPER(?:ED)?\b|(?<!\d)6211(?!\d)',s):return 'unsupported'
    families={k for k, patterns in _CODES.items() if any(re.search(p,s) for p in patterns)}
    series=whitworth_series(s)
    if series or re.search(r'\b(?:BS\s*84|DIN\s*477)(?!\d)',s):
        families.add(series.lower() if series else 'whitworth')
    # Descriptions in KOMPAS may be in Russian or English, with no standard number.
    if re.search(r'ТРАПЕЦ|TRAPEZOID',s):families.add('trapezoid')
    if re.search(r'УПОРН|BUTTRESS',s):families.add('buttress')
    if re.search(r'ТРУБН|\bPIPE\b|\bBSPP\b',s):
        if 'pipe' in families or re.search(r'ЦИЛИНДРИЧ|CYLINDRICAL|PARALLEL|BSPP',s):families.add('pipe')
        elif not families:return 'unsupported'
    # 'metric trapezoidal' is a trapezoid, not a second family.
    if not families and re.search(r'МЕТРИЧЕСК|\bMETRIC\b|(?:^|[^A-ZА-Я0-9])[MМ](?:$|[^A-ZА-Я0-9])',s):
        if not re.search(r'ДЮЙМ|\bINCH\b',s):families.add('metric')
    if len(families)>1:return 'conflict'
    if families:return next(iter(families))
    if re.search(r'ДЮЙМ|\bINCH\b|\bWHITWORTH\b|ТРУБ|МНОГОЗАХОД|MULTI[- ]?START',s):return 'unsupported'
    return ''

COARSE = {1:.25,1.2:.25,1.4:.3,1.6:.35,1.8:.35,2:.4,2.2:.45,2.5:.45,3:.5,3.5:.6,4:.7,4.5:.75,5:.8,6:1,7:1,8:1.25,9:1.25,10:1.5,11:1.5,12:1.75,14:2,16:2,18:2.5,20:2.5,22:2.5,24:3,27:3,30:3.5,33:3.5,36:4,39:4,42:4.5,45:4.5,48:5,52:5,56:5.5,60:5.5,64:6}
# Nominal size and TPI, based on the BS 84 coarse/fine series tables.
# Reference dimensions only, not a substitute for the model's actual catalogue.
BSW = ('1/16:60 3/32:48 1/8:40 5/32:32 3/16:24 7/32:24 1/4:20 5/16:18 3/8:16 7/16:14 1/2:12 5/8:11 3/4:10 7/8:9 1:8 1+1/8:7 1+1/4:7 1+3/8:6 1+1/2:6 1+5/8:5 1+3/4:5 1+7/8:4.5 2:4.5 2+1/4:4 2+1/2:4 2+3/4:3.5 3:3.5 3+1/4:3.25 3+1/2:3.25 3+3/4:3 4:3 4+1/4:2.875 4+1/2:2.875 4+3/4:2.75 5:2.75 5+1/4:2.625 5+1/2:2.625 5+3/4:2.5 6:2.5')
BSF = ('3/16:32 7/32:28 1/4:26 9/32:26 5/16:22 3/8:20 7/16:18 1/2:16 9/16:16 5/8:14 11/16:14 3/4:12 13/16:12 7/8:11 1:10 1+1/8:9 1+1/4:9 1+3/8:8 1+1/2:8 1+5/8:8 1+3/4:7 2:7 2+1/4:6 2+1/2:6 2+3/4:6 3:5 3+1/4:5 3+1/2:4.5 3+3/4:4.5 4:4.5 4+1/4:4')

def fmt(n):
    return ('%.6f'%float(n)).rstrip('0').rstrip('.').replace('.',',')

def whitworth(nom,pitch,series):
    if series not in ('BSF','BSW'):return ''
    found=[]
    for entry in (BSF if series=='BSF' else BSW).split():
        size,tpi=entry.split(':');d=float(sum(Fraction(x) for x in size.split('+')))*25.4
        # Accept model values rounded to two/three decimal places, not a nearest-size guess.
        if abs(nom-d)<=.01 and abs(pitch-25.4/float(tpi))<=.0051:
            found.append(f'{size.replace("+"," ")}-{tpi} {series}')
    return found[0] if len(found)==1 else ''

def native_family(text):
    s=str(text or '').strip().upper()
    if re.match(r'^[MМ]\s*\d',s):return 'metric'
    if re.match(r'^G\s*\d',s):return 'pipe'
    if re.match(r'^TR\s*\d',s):return 'trapezoid'
    if re.match(r'^S\s*\d',s):return 'buttress'
    if re.search(r'\bBSF\b',s) and re.search(r'\d',s):return 'bsf'
    if (re.search(r'\bBSW\b',s) or re.match(r'^W\s*\d',s)) and re.search(r'\d',s):return 'bsw'
    return ''

def clean_native(text):
    s=' '.join(str(text or '').split())
    # Do not place API filenames, multiline notes or arbitrary labels in dimensions.
    if not s or len(s)>100 or re.search(r'[|;<>\\]|\b(?:ГОСТ|GOST|ISO|DIN)\b',s,re.I):return ''
    if not native_family(s):return ''
    # Keep a native multi-start designator, pitch, tolerance and any other size suffix.
    s=re.sub(r'^[MmМм]\s*(?=\d)','М',s)
    s=re.sub(r'^[Tt][Rr]\s*(?=\d)','Tr ',s)
    s=re.sub(r'^([GgSs])\s*(?=\d)',lambda m:m.group(1).upper()+' ',s)
    s=re.sub(r'(?<=\d)\s*[xXхХ×]\s*(?=[\dLlРP])','×',s)
    s=re.sub(r'(?<=\d)\.(?=\d)',',',s)
    return s

def designation(nom,pitch,standard,native='',pipe_sizes=()):
    if not (isfinite(nom) and isfinite(pitch) and nom>0 and pitch>0):return '', 'некорректные параметры'
    fam=family(standard)
    native=clean_native(native);nf=native_family(native)
    if fam=='whitworth' and nf in ('bsf','bsw'):fam=nf
    if native and fam==nf:return native,'API Designation'
    if native and fam and fam not in ('unsupported','conflict') and nf!=fam:return '', 'обозначение API противоречит стандарту'
    if fam in ('','unsupported','conflict','whitworth'):return '', 'тип резьбы или серия не определены'
    if re.search(r'МНОГОЗАХОД|MULTI[- ]?START',normalized(standard)):
        return '', 'не получено обозначение многозаходной резьбы'
    if fam=='metric':
        coarse=abs(COARSE.get(nom,-1)-pitch)<=1e-8
        # A fine-series identifier should retain explicit pitch even if nominal equals a coarse pair.
        fine=bool(re.search(r'\bFINE\b|МЕЛК',normalized(standard)))
        return 'М'+fmt(nom)+('×'+fmt(pitch) if not coarse or fine else ''),'резерв: номинал и шаг'
    if fam in ('trapezoid','buttress'):
        return ('Tr ' if fam=='trapezoid' else 'S ')+fmt(nom)+'×'+fmt(pitch),'резерв: номинал и шаг (однозаходное обозначение)'
    if fam=='pipe':
        candidates=[name for name,d,p in pipe_sizes if abs(nom-d)<=.002 and abs(pitch-p)<=.002]
        return ('G '+candidates[0],'резерв: табличный размер') if len(candidates)==1 else ('','нет точного табличного размера G')
    if fam in ('bsf','bsw'):
        out=whitworth(nom,pitch,fam.upper())
        return (out,'резерв: таблица BS 84') if out else ('','нет точной пары диаметра и TPI в справочнике')
    return '', 'нет обозначения'

# Extract only standard references, not internal library filenames.
_REF = re.compile(r'(?<![A-ZА-Я0-9])(?:ANSI\s*/\s*ASME\s*B\s*1\s*\.\s*13\s*M|(?:ANSI|ASME)\s*B\s*1\s*\.\s*13\s*M|B\s*1\s*\.\s*13\s*M|(?:ГОСТ|GOST)\s*\d+(?:\s*[-–]\s*\d+)?|(?:ISO|DIN|BS)\s*\d+(?:(?:\s*[-:/]\s*)\d+)*)(?![A-ZА-Я0-9])',re.I)

def standard_refs(raw):
    s=normalized(raw)
    refs=[]
    for m in _REF.finditer(s):
        v=re.sub(r'\s+',' ',m.group(0)).strip().replace('GOST','ГОСТ')
        v=re.sub(r'^(ГОСТ|ISO|DIN|BS)(?=\d)',r'\1 ',v)
        v=re.sub(r'\s*([-:/])\s*',r'\1',v)
        if v not in refs:refs.append(v)
    if not any(x.startswith('ГОСТ') for x in refs):
        # KOMPAS GOST identifiers may consist solely of a number after cilN_.
        m=re.search(r'(?<!\d)(24705|8724|9150|6357|10177|24737)(\s*[-–]\s*\d{2,4})?(?!\d)',s)
        if m:refs.insert(0,'ГОСТ '+re.sub(r'\s+','',m.group(0)))
    return refs
