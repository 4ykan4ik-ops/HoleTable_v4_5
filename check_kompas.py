# -*- coding: utf-8 -*-
"""Local live read/analysis check against a running KOMPAS (Windows).
No write/rename/mark/table/save operations. Use copies: read() may activate
views/documents and temporarily open a linked model or sketch fragment.
"""
import argparse
import sys
import platform
import struct
from datetime import datetime
from pathlib import Path
from core import (Mark, circle_candidates, profile_candidates, centre_groups,
                  review_pending, plan, coordinate_table)

REPORT = Path(__file__).with_name('KOMPAS_live_check.txt')


def check_document(k, log):
    doc = k.a7.ActiveDocument
    if doc is None: raise RuntimeError('No active document')
    suffix = Path(str(doc.PathName)).suffix.lower()
    log(f'Active document: {suffix or "unsaved"}; DocumentType={int(doc.DocumentType)}')
    if suffix == '.m3d':
        features = k.read_model()
        log(f'Model features read: {len(features)}; complete parameters: {sum(a.complete for a in features)}; incomplete: {sum(not a.complete for a in features)}')
        log(f'Pattern instances read: {sum(a.instance for a in features)}')
        log(f'Pattern report entries: {len(getattr(k,"pattern_report",[]))}')
        # Report counts, not feature names or coordinates. Review every pattern report in the UI.
        if getattr(k,'pattern_report',[]):
            log('REVIEW REQUIRED: pattern coverage must be checked against physical features.')
        return 2 if not features or any(not a.complete for a in features) or getattr(k,'pattern_report',[]) else 0
    if suffix != '.cdw':
        raise RuntimeError('Open a saved M3D or CDW copy')
    views, current = k.available_views()
    log(f'Associated M3D views: {len(views)}')
    if not views: raise RuntimeError('No associated M3D views')
    numbers = [v[0] for v in views]
    number = current if current in numbers else numbers[0]
    log(f'Chosen view: {number} (current associated view, or first available)')
    features, circles = k.read(number)
    log(f'Features: {len(features)}; circular contours: {len(circles)}; associations: {len(k.associations)}; closed profiles: {len(k.profiles)}')
    centres = centre_groups(circles)
    marks = [Mark(a,x,y,radius=r) for a,x,y,r in circle_candidates(circles,features,include_provisional=True,associations=k.associations)]
    marks.extend(profile_candidates(k.profiles,features,marks,include_provisional=True))
    occupied={(round(c[1],6),round(c[2],6)) for c in centres}
    for _,w,l,x,y in k.profiles:
        key=(round(x,6),round(y,6))
        if key not in occupied: centres.append((0,x,y,max(w,l)/2,1));occupied.add(key)
    missing,pending=review_pending(marks,centres,set())
    log(f'Centres: {len(centres)}; assigned: {len(marks)}; unassigned: {len(missing)}; incomplete types: {len(pending)}')
    if marks and not missing and not pending:
        _,r,labels=plan(marks,False)
        _,cr=coordinate_table(labels,k.view_bounds)
        log(f'Preview only: summary rows {len(r)}, coordinate rows {len(cr)}')
        if getattr(k,'pattern_report',[]):
            log('REVIEW REQUIRED: pattern coverage must be verified.')
            return 2
        return 0
    log('REVIEW REQUIRED: use Hole Table UI to confirm types/centres. No marking written.')
    return 2


def check_open_documents(k, log):
    """Explicit opt-in: snapshot saved open M3D/CDW copies, restore active document.
    Verify each activation by full path, not display name. No document saving.
    """
    from kompas import indexed, pathkey, same
    original = k.a7.ActiveDocument
    if original is None: raise RuntimeError('No active document to restore')
    docs = k.a7.Documents
    targets = []
    seen=set()
    for i in range(int(docs.Count)):
        d = indexed(docs,'Item',i)
        path = str(d.PathName or '')
        suffix = Path(path).suffix.lower()
        if suffix in ('.m3d','.cdw') and Path(path).is_absolute() and pathkey(path) not in seen:
            targets.append((d,path,suffix));seen.add(pathkey(path))
    log(f'Saved open test documents: {len(targets)}')
    if not targets: return 1
    outcomes=[]
    expected={'.m3d','.cdw'}
    missing=expected-{s for _,_,s in targets}
    if missing:
        log('REVIEW REQUIRED: not both document types are open; missing '+', '.join(sorted(missing)))
        outcomes.append(2)
    try:
        for i,(doc,path,suffix) in enumerate(targets,1):
            log(f'--- Document {i}/{len(targets)} ({suffix}) ---')
            try:
                doc.Active=True
                active=k.a7.ActiveDocument
                if active is None or pathkey(str(active.PathName))!=pathkey(path):
                    raise RuntimeError('Document activation not confirmed')
                result=check_document(k,log)
                log(f'Document {i} read status: '+{0:'OK',1:'ERROR',2:'REVIEW REQUIRED'}.get(result,'ERROR'))
                outcomes.append(result)
            except Exception as exc:
                log(f'Document {i} ERROR: {type(exc).__name__}; HRESULT={getattr(exc,"hresult",None)}')
                outcomes.append(1)
    finally:
        try:
            original.Active=True
            active=k.a7.ActiveDocument
            if active is None or not same(active,original):
                raise RuntimeError('Original active document restoration not confirmed')
            log('Original active document restored: OK')
        except Exception as exc:
            log(f'Original active document restore: ERROR {type(exc).__name__}; HRESULT={getattr(exc,"hresult",None)}')
            outcomes.append(1)
    return 1 if 1 in outcomes else 2 if 2 in outcomes else 0


def check_live(all_open=False):
    lines = [f'{datetime.now().isoformat(timespec="seconds")} | Hole Table v4.3',
             f'Python {platform.python_version()} | {platform.system()} | {struct.calcsize("P")*8} bit',
             'Mode: live read / no document saving or writing.',
             'Scope: all open saved M3D/CDW copies' if all_open else 'Scope: active document only']
    def log(message): lines.append(message); print(message)
    code = 1
    try:
        if sys.platform != 'win32':
            log('NOT RUN: Windows and running KOMPAS-3D are required.')
            code=2
        else:
            from kompas import Kompas
            k = Kompas()
            log('Connect API5/API7: OK (running KOMPAS)')
            code=check_open_documents(k,log) if all_open else check_document(k,log)
            log('Read workflow completed; result does not verify physical feature coverage or actual CAD writes.')
    except Exception as exc:
        # Avoid dumping paths and design names into an automatically generated report.
        log(f'ERROR: {type(exc).__name__}; HRESULT={getattr(exc,"hresult",None)}')
        log('Details: use Diagnose.cmd or the application journal; review contents before sharing.')
    finally:
        lines.append('Write / rename / marking / editable tables / A4 sheets: NOT TESTED by this script.')
        lines.append(f'Overall read result: '+{0:'OK',1:'ERROR',2:'REVIEW REQUIRED / NOT RUN'}.get(code,'ERROR'))
        with REPORT.open('a',encoding='utf-8') as out:out.write('\n'.join(lines)+'\n\n')
        print(f'Report: {REPORT.name}')
    return code


if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--all-open',action='store_true',help='Check all open saved test copies; close unrelated documents first')
    raise SystemExit(check_live(all_open=p.parse_args().all_open))
