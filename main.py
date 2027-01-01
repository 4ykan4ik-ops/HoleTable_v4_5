import tkinter as tk
from tkinter import ttk,messagebox,filedialog,simpledialog
import csv,traceback
from tkinter import font as tkfont
from pathlib import Path
from datetime import datetime
from collections import defaultdict
from stk_theme import STKTheme
from core import Feature,Mark,plan,f,circle_candidates,merge_marks,parse_centres,model_summary,managed_name,centre_groups,spec_key,profile_candidates,MarkFont,table_to_tsv,paginate_table_rows,apply_feature_review,feature_standard,model_options_for_centre,A4_COORD_AREA,review_pending,replace_model_assignments,reserved_letters

class App:
    def __init__(self,root):
        self.root=root;root.title('KOMPAS Hole Table | v4.5 / СТК Enterprise');root.geometry('1500x920');root.minsize(1100,760)
        self.mark_font=MarkFont();self.coord_table_written=False;self.use_table_layer=tk.BooleanVar(value=True);self.metric_assumption=tk.BooleanVar(value=False);self.rename_all=tk.BooleanVar(value=True);self.mk=None;self.dk=None;self.mfeatures=[];self.dfeatures=[];self.circles=[];self.marks=[];self.written=False;self.table_written=False;self.frozen_plan=None;self.errors=[]
        self.theme=STKTheme(root);self.theme.header(self.logs)
        work=self.theme.workspace()
        body=ttk.Frame(work,padding=8,style='Card.TFrame');body.pack(fill='both',expand=True,padx=16,pady=(12,24))
        self.tabs=ttk.Notebook(body);self.tabs.pack(fill='both',expand=True)
        p=ttk.Frame(self.tabs,padding=8);self.tabs.add(p,text='Работа с моделью',image=self.theme.icons['navigator'],compound='left')
        self.ms=tk.StringVar(value='Откройте сохранённую копию M3D в КОМПАС. Чертёж не нужен.')
        ttk.Label(p,textvariable=self.ms,wraplength=1050).pack(anchor='w',pady=5)
        bar=ttk.Frame(p);bar.pack(fill='x',pady=5)
        self.button(bar,'1. Анализ модели',self.read_model)
        self.mb_edit=self.button(bar,'Уточнить параметры',self.edit_model)
        self.mb_confirm=self.button(bar,'Подтвердить распознанные вырезы',self.confirm_model)
        self.mb_status=self.button(bar,'Применить Статус/Замечание',self.apply_model_status)
        bar=ttk.Frame(p);bar.pack(fill='x',pady=(0,5))
        self.mb_rename=self.button(bar,'2. Применить имена',self.rename)
        self.button(bar,'Обновить названия',self.update_names)
        self.mb_patterns=self.button(bar,'Массивы',self.show_patterns)
        ttk.Checkbutton(p,text='Неопределённая резьба — метрическая (только если подтверждено по модели)',variable=self.metric_assumption).pack(anchor='w')
        ttk.Checkbutton(p,text='Обновлять также нестандартные имена подтверждённых отверстий и вырезов',variable=self.rename_all,command=self.refresh_model).pack(anchor='w')
        ttk.Label(p,text='Старое и предлагаемое имя. Двойной щелчок — уточнение параметров. Выберите одну или несколько строк и примените статус / замечание.',wraplength=1000).pack(anchor='w')
        ttk.Label(p,text='* Считаны исходные контуры и доступные экземпляры массивов. Непрочитанные позиции и итоговую геометрию проверьте в отчёте «Массивы».',wraplength=1000).pack(side='bottom',anchor='w',pady=4)
        self.ft=self.tree(p,['Операция','Новое имя','Тип','Контуров*','Статус / замечание'],[200,420,130,75,260],6)
        self.ft.bind('<Double-1>',lambda e:self.safe(self.edit_model));self.ft.bind('<<TreeviewSelect>>',lambda e:self.update_buttons())
        ttk.Label(p,text='Сводка подтверждённых типоразмеров модели').pack(anchor='w',pady=(8,2))
        self.st=self.tree(p,['Тип','Размеры','Операций','Контуров / исходных элементов*'],[150,420,80,240],3)
        p=ttk.Frame(self.tabs,padding=8);self.tabs.add(p,text='Работа с чертежом',image=self.theme.icons['properties'],compound='left')
        self.ds=tk.StringVar(value='Откройте копию CDW. При анализе выберите ассоциативный вид.')
        ttk.Label(p,textvariable=self.ds,wraplength=1050).pack(anchor='w',pady=5)
        bar=ttk.Frame(p);bar.pack(fill='x',pady=5)
        self.button(bar,'1. Анализ чертежа',self.read_drawing)
        self.db_review=self.button(bar,'2. Проверить / уточнить элементы',self.review)
        self.db_write=self.button(bar,'3. Маркировка отверстий',self.write)
        bar=ttk.Frame(p);bar.pack(fill='x',pady=(0,5))
        self.db_table=self.button(bar,'4. Вставить сводную таблицу',self.insert_table)
        self.db_coord=self.button(bar,'5. Вставить таблицу координат',self.insert_coordinate_table)
        self.db_csv=self.button(bar,'CSV',self.export)
        self.db_count=self.button(bar,'\u041a\u043e\u043b\u0438\u0447\u0435\u0441\u0442\u0432\u043e \u043e\u0442\u0432\u0435\u0440\u0441\u0442\u0438\u0439',self.dimension_hole_count)
        options=ttk.Frame(p);options.pack(fill='x',pady=5)
        self.mode=tk.StringVar(value='Буквы');ttk.Label(options,text='Обозначения:').pack(side='left')
        self.mode_box=ttk.Combobox(options,textvariable=self.mode,values=['Буквы','Цифры'],state='readonly',width=9);self.mode_box.pack(side='left',padx=4)
        self.base_widgets=[]
        self.vars={}
        for k,t,v in [('bx','База X','0'),('by','Y','0')]:
            ttk.Label(options,text=t).pack(side='left',padx=(8,2));a=tk.StringVar(value=v);self.vars[k]=a;entry=ttk.Entry(options,textvariable=a,width=8);entry.pack(side='left')
            if k in ('bx','by'):self.base_widgets.append(entry)
        self.down=tk.BooleanVar(value=True);self.down_box=ttk.Checkbutton(options,text='Y вниз',variable=self.down);self.down_box.pack(side='left',padx=5)
        eskd=ttk.Frame(p);eskd.pack(fill='x',pady=3)
        self.reserved=tk.StringVar(value='')
        ttk.Label(eskd,text='Занятые буквы (разрезы, виды, другие листы):').pack(side='left')
        self.reserved_entry=ttk.Entry(eskd,textvariable=self.reserved,width=28);self.reserved_entry.pack(side='left',padx=5)
        ttk.Label(eskd,text='Общий шрифт букв и цифр — настройка ниже.').pack(side='left',padx=8)
        ttk.Checkbutton(p,text='Создавать / использовать отдельный слой «HoleTable — таблицы» для таблиц КОМПАС',variable=self.use_table_layer).pack(anchor='w',pady=(2,4))
        fontbar=ttk.Frame(p);fontbar.pack(fill='x',pady=3)
        self.font_button=self.button(fontbar,'Шрифт маркировки',self.font_dialog)
        self.font_update=self.button(fontbar,'Обновить шрифт меток',self.update_mark_font)
        self.font_status=tk.StringVar(value=f'Шрифт: {self.mark_font.name}, {self.mark_font.height:g} мм')
        ttk.Label(fontbar,textvariable=self.font_status).pack(side='left')
        self.count=tk.StringVar(value='Нет результатов анализа');ttk.Label(p,textvariable=self.count,font=self.theme.fonts['panel']).pack(anchor='w',pady=5)
        ttk.Label(p,text='Предпросмотр таблиц. Ctrl+C — копировать выделенное; правая кнопка мыши — меню копирования.',wraplength=1000).pack(anchor='w')
        ttk.Label(p,text='Проверьте каждый тип и положение. Таблицы создаются отдельно как редактируемые объекты КОМПАС. Файл не сохраняется автоматически.',wraplength=1000).pack(side='bottom',anchor='w',pady=4)
        self.preview_tabs=ttk.Notebook(p);self.preview_tabs.pack(fill='both',expand=True)
        summary_frame=ttk.Frame(self.preview_tabs,padding=2);coord_frame=ttk.Frame(self.preview_tabs,padding=2)
        self.preview_tabs.add(summary_frame,text='Сводная таблица',image=self.theme.icons['components'],compound='left')
        self.preview_tabs.add(coord_frame,text='Таблица координат',image=self.theme.icons['layers'],compound='left')
        self.pt=self.tree(summary_frame,['Обозначение','Кол.','Тип','Размеры, мм','Примечание',''],[100,80,170,400,240,200],6)
        ttk.Label(coord_frame,text='СК вида: начало в верхнем левом углу геометрии, X вправо, Y вниз. Размеры в мм без масштаба листа.',wraplength=970).pack(side='bottom',anchor='w',pady=4)
        self.ct=self.tree(coord_frame,['Обозначение','Наименование','X, мм','Y, мм','Стандарт'],[120,380,100,100,300],6)
        self.confirmed=False;self.candidates=[];self.excluded=set()
        for a in [self.mode,self.down,self.vars['bx'],self.vars['by'],self.reserved]:a.trace_add('write',lambda *_:self.refresh_preview())
        self.summary_headers()
        self.update_buttons()
    def button(self,p,label,fn):
        primary=label.startswith(('1.','2.','3.','4.','5.')) or label=='Уточнить из модели'
        b=ttk.Button(p,text=label,style='Primary.TButton' if primary else 'TButton',command=lambda:self.safe(fn));b.pack(side='left',padx=(0,5));return b
    def tree(self,parent,cols,widths,height):
        frame=ttk.Frame(parent);frame.pack(fill='both',expand=True);tree=ttk.Treeview(frame,columns=tuple(range(len(cols))),show='headings',height=height,selectmode='extended')
        for i,(c,w) in enumerate(zip(cols,widths)):tree.heading(str(i),text=c);tree.column(str(i),width=w,minwidth=45,stretch=True)
        sy=ttk.Scrollbar(frame,orient='vertical',command=tree.yview);sx=ttk.Scrollbar(frame,orient='horizontal',command=tree.xview);tree.configure(yscrollcommand=sy.set,xscrollcommand=sx.set);sy.pack(side='right',fill='y');sx.pack(side='bottom',fill='x');tree.pack(fill='both',expand=True)
        self.theme.style_tree(tree)
        self.enable_tree_copy(tree)
        return tree
    def enable_tree_copy(self,tree):
        menu=tk.Menu(tree,tearoff=False)
        menu.add_command(label='Копировать выделенные строки',command=lambda:self.copy_tree(tree,False))
        menu.add_command(label='Копировать всю таблицу',command=lambda:self.copy_tree(tree,True))
        menu.add_separator();menu.add_command(label='Выделить все строки',command=lambda:self.select_tree_all(tree))
        tree.bind('<Control-c>',lambda e:self.copy_tree(tree,False))
        tree.bind('<Control-C>',lambda e:self.copy_tree(tree,False))
        tree.bind('<Control-a>',lambda e:self.select_tree_all(tree))
        tree.bind('<Control-A>',lambda e:self.select_tree_all(tree))
        def popup(event):
            row=tree.identify_row(event.y)
            if row and row not in tree.selection():tree.selection_set(row)
            try:menu.tk_popup(event.x_root,event.y_root)
            finally:menu.grab_release()
            return 'break'
        tree.bind('<Button-3>',popup)
    def select_tree_all(self,tree):
        tree.selection_set(tree.get_children());tree.focus_set();return 'break'
    def copy_tree(self,tree,all_rows=False):
        all_columns=list(tree['columns']);visible=list(tree['displaycolumns'])
        columns=all_columns if visible==['#all'] else visible
        indices=[all_columns.index(str(c)) for c in columns]
        headers=[str(tree.heading(c).get('text','')) for c in columns]
        selected_set=set(tree.get_children()) if all_rows or not tree.selection() else set(tree.selection())
        selected=[iid for iid in tree.get_children() if iid in selected_set]
        rows=[]
        for i in selected:
            vals=list(tree.item(i,'values'));rows.append([str(vals[j]) if j<len(vals) else '' for j in indices])
        text=table_to_tsv(headers,rows)
        self.root.clipboard_clear();self.root.clipboard_append(text);self.root.update_idletasks()
        return 'break'
    def fill(self,t,rows):
        t.delete(*t.get_children());
        for index,(iid,vals) in enumerate(rows):
            t.insert('','end',iid=str(iid),values=vals)
            self.theme.style_row(t,str(iid),index)
    def update_buttons(self):
        if not hasattr(self,'db_write'):return
        for b,ok in [(self.mb_edit,bool(self.ft.selection()) and self.mk is not None),(self.mb_status,bool(self.ft.selection()) and self.mk is not None),(self.mb_confirm,self.mk is not None and any(a.provisional and not a.complete for a in self.mfeatures)),(self.mb_rename,self.mk is not None and any(a.renameable for a in self.mfeatures)),(self.mb_patterns,self.mk is not None),(self.font_button,True),(self.font_update,self.written and self.dk is not None),(self.db_review,self.dk is not None and not self.written),(self.db_write,self.dk is not None and self.confirmed and bool(self.marks) and not self.written),(self.db_table,self.dk is not None and self.written and not self.table_written),(self.db_coord,self.dk is not None and self.written and not self.coord_table_written),(self.db_csv,bool(self.marks) and self.confirmed)]:b.state(['!disabled'] if ok else ['disabled'])
        self.db_count.state(['!disabled'] if self.dk is not None and self.confirmed and bool(self.marks) else ['disabled'])
        self.mode_box.configure(state='disabled' if self.written else 'readonly')
        for w in self.base_widgets+[self.down_box]:w.state(['disabled'] if self.written else ['!disabled'])
        for w in (self.reserved_entry,):w.state(['disabled'] if self.written or self.mode.get()=='Цифры' else ['!disabled'])
    def safe(self,c):
        try:c()
        except Exception as e:
            detail=traceback.format_exc();self.errors.append(detail)
            try:
                with Path(__file__).with_name('HoleTable_errors.log').open('a',encoding='utf-8') as log:log.write(datetime.now().isoformat()+'\n'+detail+'\n')
            except OSError:pass
            messagebox.showerror('Hole Table',str(e)+'\n\nПодробности: кнопка «Журнал».',parent=self.root)
        finally:self.update_buttons()
    def read_model(self):
        from kompas import Kompas
        self.mk=None;self.mfeatures=[];self.refresh_model();self.ms.set('Анализ модели…');self.root.update_idletasks()
        k=Kompas(assume_metric=self.metric_assumption.get())
        try:self.mfeatures=k.read_model()
        except Exception:self.errors.extend(k.log);self.ms.set('Анализ не завершён. Откройте журнал.');raise
        self.mk=k;self.refresh_model();self.ms.set(f'Модель: {Path(k.source).name} | операций: {len(self.mfeatures)} | без резьбы: {sum(a.thread_enabled is False for a in self.mfeatures)} | резьбовых: {sum(a.thread_enabled is True for a in self.mfeatures)} | требуют проверки: {sum(not a.complete for a in self.mfeatures)} | экземпляров массива: {sum(a.instance for a in self.mfeatures)}')
    def refresh_model(self):
        for a in self.mfeatures:a.force_name=self.rename_all.get()
        def status_text(a):
            default=('Экземпляр' if a.instance and a.complete else 'К записи' if a.renameable else 'Имя актуально' if a.complete and a.old==a.new else 'Имя сохранено' if a.complete else 'Проверить')
            status=a.review_status if a.review_status!='Не проверено' else default
            details=[v for v in (a.review_note,a.note,a.warning) if v]
            return status+('; '+'; '.join(details) if details else '')
        self.fill(self.ft,[(a.id,[a.old,a.new if a.complete else a.kind+' '+a.size,a.kind,a.count if a.complete or a.radius>0 else '—',status_text(a)]) for a in self.mfeatures])
        groups=defaultdict(list)
        for a in self.mfeatures:
            if a.complete:groups[spec_key(a)].append(a)
        self.fill(self.st,[(i,[k[0],k[1],len(v),sum(a.count for a in v)]) for i,(k,v) in enumerate(sorted(groups.items()))])
        self.update_buttons()
    def edit_params(self,a,parent):
        kind=simpledialog.askstring('Тип','Тип элемента',initialvalue=a.kind,parent=parent)
        if not kind or not kind.strip():return False
        size=simpledialog.askstring('Параметры','Размеры, резьба, глубина, фаска, допуск (без диаметра сверления для резьбы):',initialvalue=a.size,parent=parent)
        if not size or not size.strip():return False
        if not messagebox.askyesno('Подтверждение','Подтвердить параметры по исходной модели?\n'+a.note+' '+a.warning,parent=parent):return False
        a.kind=kind.strip();a.size=size.strip();apply_feature_review(a,'Проверено',a.review_note,verified=True);return True
    def confirm_model(self):
        fs=[a for a in self.mfeatures if a.provisional and not a.complete]
        if fs and messagebox.askyesno('Подтверждение',f'Подтвердить параметры {len(fs)} распознанных вырезов? Проверьте глубину, отсутствие дополнительных операций фаски, резьбы и уклона, а также соответствие конечной геометрии.',parent=self.root):
            for a in fs:apply_feature_review(a,'Проверено',a.review_note,verified=True)
            self.refresh_model()
    def edit_model(self):
        a=next((a for a in self.mfeatures if a.id in self.ft.selection()),None)
        if a and self.edit_params(a,self.root):self.refresh_model()
    def apply_model_status(self):
        selected_ids=set(self.ft.selection())
        selected=[a for a in self.mfeatures if a.id in selected_ids]
        if not selected:raise ValueError('Выберите одну или несколько операций в таблице имён модели')
        t=tk.Toplevel(self.root);t.title('Применить статус / замечание');t.transient(self.root);t.grab_set();t.geometry('560x360');t.minsize(500,320)
        fr=ttk.Frame(t,padding=12);fr.pack(fill='both',expand=True)
        ttk.Label(fr,text=f'Выбрано операций: {len(selected)}',font=self.theme.fonts['section']).pack(anchor='w',pady=(0,8))
        ttk.Label(fr,text='Статус для выбранных операций').pack(anchor='w')
        status=tk.StringVar(value='Проверено')
        combo=ttk.Combobox(fr,textvariable=status,state='readonly',values=['Проверено','Требует уточнения','Не переименовывать'],width=32);combo.pack(anchor='w',pady=4)
        verified=tk.BooleanVar(value=False)
        ttk.Checkbutton(fr,text='Я проверил тип, размеры и предлагаемое имя в дереве модели',variable=verified).pack(anchor='w',pady=5)
        ttk.Label(fr,text='Замечание / комментарий (будет применён ко всем выбранным строкам)').pack(anchor='w',pady=(8,2))
        note=tk.Text(fr,height=6,wrap='word');note.pack(fill='both',expand=True)
        prior=next((a.review_note for a in selected if a.review_note), '')
        if prior:note.insert('1.0',prior)
        def apply():
            value=status.get();comment=note.get('1.0','end-1c').strip()
            if value=='Проверено' and not verified.get():
                messagebox.showwarning('Подтверждение','Установите флажок только после проверки типа, размеров и имени каждой выбранной операции.',parent=t);return
            for a in selected:
                apply_feature_review(a,value,comment,verified=verified.get())
            self.refresh_model();t.destroy()
            self.ms.set(self.ms.get()+f' | применён статус «{value}» к {len(selected)} операциям')
        bar=ttk.Frame(fr);bar.pack(fill='x',pady=(8,0))
        ttk.Button(bar,text='Применить',command=apply).pack(side='right',padx=(5,0))
        ttk.Button(bar,text='Отмена',command=t.destroy).pack(side='right')
    def rename(self):
        if not self.mk:return
        fs=[a for a in self.mfeatures if a.renameable]
        if not fs:return
        if not messagebox.askyesno('Переименование',f'Переименовать {len(fs)} операций модели {Path(self.mk.source).name}?\nПроверьте предложенные имена. Будут обновлены имена согласно флажку на вкладке модели (включая пользовательские, если он установлен). Файл автоматически не сохраняется.',parent=self.root):return
        n=self.mk.rename(fs);
        if not self.written:
            self.confirmed=False;self.dk=None;self.marks=[];self.frozen_plan=None;self.refresh_preview();self.ds.set('После переименования выполните новый анализ чертежа.');
        self.errors.extend(self.mk.log);self.read_model();self.ms.set(self.ms.get()+f' | обновлено имён: {n}');messagebox.showinfo('Модель',f'Переименовано: {n}. Проверьте дерево построения в КОМПАС.')
    def update_names(self):
        # Fresh scan of active model, followed by the same confirmation and safe write.
        self.read_model()
        if not any(a.renameable for a in self.mfeatures):
            messagebox.showinfo('Модель','Нет подтверждённых изменений имён. Проверьте список и предупреждения.',parent=self.root);return
        self.rename()
    def show_patterns(self):
        t=tk.Toplevel(self.root);t.title('Массивы — результаты чтения');t.geometry('1000x420')
        ttk.Label(t,text='Считаются только прочитанные отдельные операции; позиции без параметров не включены в итог. Базовый объект не дублируется.',wraplength=950).pack(anchor='w',padx=8,pady=8)
        tree=self.tree(t,['Массив','Исходные объекты','Новых контуров','Статус'],[180,240,120,420],8)
        report=getattr(self.mk,'pattern_report',[]);self.fill(tree,[(i,r) for i,r in enumerate(report)])
        if not report:ttk.Label(t,text='Массивы не найдены.').pack()
        def copy():
            t.clipboard_clear();t.clipboard_append('\n'.join('\t'.join(r) for r in report))
        ttk.Button(t,text='Копировать отчёт',command=copy).pack(pady=8)
    def font_dialog(self):
        t=tk.Toplevel(self.root);t.title('Шрифт маркировки');t.transient(self.root);t.grab_set();t.resizable(False,False)
        fr=ttk.Frame(t,padding=12);fr.pack(fill='both',expand=True)
        current=self.mark_font or MarkFont()
        ttk.Label(fr,text='Одинаковый шрифт для букв и цифр. Таблицы используют настройки КОМПАСа.').grid(row=0,column=0,columnspan=2,sticky='w',pady=5)
        names=sorted(set(tkfont.families(self.root))|{'GOST type A','GOST type B','Arial','Times New Roman','ISOCPEUR'},key=str.casefold)
        vals={}
        for i,(key,label,val) in enumerate([('name','Шрифт',current.name),('height','Высота на листе, мм',current.height),('width','Коэффициент ширины',current.width),('angle','Угол на листе, °',current.angle),('offset','Отступ от контура, мм',current.offset)],1):
            ttk.Label(fr,text=label).grid(row=i,column=0,sticky='w',pady=4);v=tk.StringVar(value=str(val));vals[key]=v
            widget=ttk.Combobox(fr,textvariable=v,values=names,width=29) if key=='name' else ttk.Entry(fr,textvariable=v,width=30);widget.grid(row=i,column=1,sticky='ew',padx=8)
        flags={key:tk.BooleanVar(value=getattr(current,key)) for key in ('bold','italic','underline')}
        for i,(key,label) in enumerate([('bold','Жирный'),('italic','Курсив'),('underline','Подчёркивание')],6):ttk.Checkbutton(fr,text=label,variable=flags[key]).grid(row=i,column=1,sticky='w')
        ttk.Label(fr,text='Для букв подчеркивание выключено. Высота задаётся непосредственно в мм. После маркировки можно обновить шрифт уже созданных меток этой сессии, не меняя таблиц.',wraplength=410).grid(row=9,column=0,columnspan=2,pady=8)
        def apply():
            args={k:float(v.get().replace(',','.')) for k,v in vals.items() if k!='name'}
            args['name']=vals['name'].get().strip();args.update({k:v.get() for k,v in flags.items()})
            self.mark_font=MarkFont(**args)
            self.font_status.set(f'Шрифт: {self.mark_font.name}, {self.mark_font.height:g} мм')
            t.destroy()
        ttk.Button(fr,text='Применить',command=lambda:self.safe(apply)).grid(row=10,column=1,sticky='e')
        ttk.Button(fr,text='Отмена',command=t.destroy).grid(row=10,column=0,sticky='w')
    def update_mark_font(self):
        if not self.dk or not self.written:return
        font=self.effective_mark_font()
        n=self.dk.update_mark_font(font,self.mode.get()=='Цифры')
        self.ds.set(f'Шрифт обновлён у {n} меток. Таблицы и обозначения не изменены.')
    def read_drawing(self):
        from kompas import Kompas
        if self.written and not messagebox.askyesno('Повторный анализ','Для повторной маркировки того же вида сначала удалите прежнее оформление. Другой вид можно оформить отдельным проходом. Продолжить?',parent=self.root):return
        self.dk=None;self.dfeatures=[];self.circles=[];self.marks=[];self.candidates=[];self.excluded=set();self.confirmed=False;self.written=False;self.table_written=False;self.coord_table_written=False;self.frozen_plan=None;self.refresh_preview();self.ds.set('Анализ чертежа и связанной модели…');self.root.update_idletasks()
        k=Kompas(assume_metric=self.metric_assumption.get())
        try:
            views,current=k.available_views()
            if not views:raise ValueError('Нет ассоциативных видов детали M3D')
            number=views[0][0]
            if len(views)>1:
                prompt='Выберите номер вида. Для исключения двойного подсчёта оформляется один вид за проход.\n'+'\n'.join(f'{n}: {name} | {angle:g}° | масштаб {scale:g}' for n,name,angle,scale in views)
                number=simpledialog.askinteger('Вид чертежа',prompt,initialvalue=current if current in [v[0] for v in views] else number,parent=self.root)
                if number is None:self.ds.set('Анализ отменён');return
                if number not in [v[0] for v in views]:raise ValueError('Выберите номер из списка')
            def choose_source(source):
                if not messagebox.askyesno('Источник вида','Связанная модель недоступна. Выбрать соответствующую копию M3D вручную?',parent=self.root):return None
                return filedialog.askopenfilename(parent=self.root,filetypes=[('Модель КОМПАС','*.m3d')])
            self.dfeatures,self.circles=k.read(number,choose_source)
        except Exception:self.errors.extend(k.log);self.ds.set('Анализ не завершён. Откройте журнал.');raise
        self.dk=k;self.candidates=centre_groups(self.circles)
        self.marks=[Mark(a,x,y,radius=r) for a,x,y,r in circle_candidates(self.circles,self.dfeatures,include_provisional=True,associations=k.associations)]
        self.marks.extend(profile_candidates(k.profiles,self.dfeatures,self.marks,include_provisional=True))
        occupied={(round(c[1],6),round(c[2],6)) for c in self.candidates}
        for _,w,l,x,y in k.profiles:
            key=(round(x,6),round(y,6))
            if key not in occupied:self.candidates.append((0,x,y,max(w,l)/2,1));occupied.add(key)
        self.ds.set(f'Вид {k.vn} | угол {k.frame.angle:g}° | масштаб {k.scale:g} | модель: {Path(k.source).name} | операций: {len(self.dfeatures)}')
        self.refresh_preview();self.review()
    def dimension_hole_count(self):
        if not self.dk or not self.confirmed:
            raise ValueError('\u0421\u043d\u0430\u0447\u0430\u043b\u0430 \u043e\u043f\u0440\u0435\u0434\u0435\u043b\u0438\u0442\u0435 \u0438 \u043f\u043e\u0434\u0442\u0432\u0435\u0440\u0434\u0438\u0442\u0435 \u043e\u0442\u0432\u0435\u0440\u0441\u0442\u0438\u044f \u0432 \u0442\u0435\u043a\u0443\u0449\u0435\u043c \u0432\u0438\u0434\u0435.')
        from dimension_count import apply_selected_count
        count,prefix=apply_selected_count(self.dk,self.marks)
        self.ds.set(f'\u041a\u043e\u043b\u0438\u0447\u0435\u0441\u0442\u0432\u043e \u043e\u0442\u0432\u0435\u0440\u0441\u0442\u0438\u0439 \u0432 \u0442\u0435\u043a\u0443\u0449\u0435\u043c \u0432\u0438\u0434\u0435: {count}. \u041f\u0440\u0435\u0444\u0438\u043a\u0441: {prefix.strip()}')
        self.dk.log.append(f'dimension count: {count}, view {self.dk.vn}; nominal preserved, document not saved')
    def review(self):
        if not self.dk or self.written:return
        t=tk.Toplevel(self.root);t.title('Проверка элементов текущего вида');t.geometry('1120x690');t.transient(self.root);t.grab_set()
        ttk.Label(t,text='Автоподбор окружностей и простых контуров. Снимите выступы и ложные совпадения. Неопределённым центрам назначьте тип из модели; пазы можно добавить списком X;Y.',wraplength=1050).pack(anchor='w',padx=10,pady=8)
        work=list(self.marks);allcs=list(self.candidates);extras=[];excluded=set(self.excluded)
        def key(x,y):return round(x,6),round(y,6)
        tree=self.tree(t,['X','Y','Габарит*','Тип','Размеры','Стандарт','Статус'],[75,75,85,130,320,260,155],11);tree.configure(selectmode='extended')
        def show():
            mapped={key(m.x,m.y):m for m in work};rows=[]
            for i,(_,x,y,r,_) in enumerate(allcs+extras):
                m=mapped.get(key(x,y));rows.append((i,[f(x),f(y),f(2*r),m.feature.kind if m else '—',m.feature.size if m else '—',feature_standard(m.feature) if m else '—',('В таблице' if m.feature.complete else 'Проверить параметры') if m else 'Исключён вручную' if key(x,y) in excluded else 'НЕ РАЗОБРАН']))
            old=tree.selection();self.fill(tree,rows)
            if old:tree.selection_set([i for i in old if tree.exists(i)])
            missing,pending=review_pending(work,allcs+extras,excluded)
            info.set(f'Назначено: {len(work)} | исключено: {len(excluded)} | без типа: {len(missing)} | типов на проверку: {len(pending)}')
        bar=ttk.Frame(t,padding=8);bar.pack(fill='x')
        opts={f'{a.id} — {a.kind}: {a.size}':a for a in self.dfeatures};v=tk.StringVar(value=next(iter(opts),''));type_combo=ttk.Combobox(bar,textvariable=v,values=list(opts),state='readonly',width=49);type_combo.pack(side='left',padx=4)
        def selected_feature():
            a=opts.get(v.get())
            if not a:raise ValueError('Нет выбранного типа из модели')
            if not a.complete and not self.edit_params(a,t):return None
            return a
        def assign():
            a=selected_feature()
            if not a:return
            chosen=[(allcs+extras)[int(i)] for i in tree.selection()]
            if not chosen:raise ValueError('Выберите центры в списке (Ctrl/Shift)')
            ks={key(x,y) for _,x,y,r,_ in chosen};work[:]=[m for m in work if key(m.x,m.y) not in ks];work.extend(Mark(a,x,y,radius=r) for _,x,y,r,_ in chosen);excluded.difference_update(ks);show()
        def exclude():
            ks={key((allcs+extras)[int(i)][1],(allcs+extras)[int(i)][2]) for i in tree.selection()};work[:]=[m for m in work if key(m.x,m.y) not in ks];excluded.update(ks);show()
        def add_centres():
            a=selected_feature()
            if not a:return
            d=tk.Toplevel(t);d.title('Центры пазов / вырезов');d.transient(t);d.grab_set();ttk.Label(d,text='X;Y на каждой строке, в СК вида, мм').pack(padx=10,pady=8);txt=tk.Text(d,width=45,height=10);txt.pack(padx=10)
            def apply():
                raw=txt.get('1.0','end').strip()
                if not raw:
                    messagebox.showwarning('Центры','Введите X;Y или закройте окно. Для существующих центров используйте «Назначить тип» или «Уточнить из модели».',parent=d);return
                try:centres=parse_centres(raw)
                except ValueError as e:messagebox.showwarning('Центры',str(e),parent=d);return
                new=[Mark(a,x,y,radius=a.radius) for x,y in centres];existing={key(x,y) for _,x,y,_,_ in allcs+extras};merged=merge_marks(work,new);extras.extend((0,m.x,m.y,m.radius,1) for m in new if key(m.x,m.y) not in existing);work[:]=merged;excluded.difference_update(key(m.x,m.y) for m in new);d.destroy();t.grab_set();show()
            self.button(d,'Добавить',apply)
            def close():d.destroy();t.grab_set()
            ttk.Button(d,text='Отмена',command=close).pack(side='left',padx=5);d.protocol('WM_DELETE_WINDOW',close)
        self.button(bar,'Назначить тип',assign);self.button(bar,'Исключить',exclude)
        def unresolved():
            mapped={key(m.x,m.y) for m in work}
            ids=[str(i) for i,(_,x,y,_,_) in enumerate(allcs+extras) if key(x,y) not in mapped and key(x,y) not in excluded]
            tree.selection_set(ids)
            if ids:tree.see(ids[0])
        self.button(bar,'Пропущенные',unresolved)
        def refine():
            chosen={key((allcs+extras)[int(i)][1],(allcs+extras)[int(i)][2]) for i in tree.selection()}
            pending={id(m.feature):m.feature for m in work if key(m.x,m.y) in chosen and not m.feature.complete}
            if pending:
                for a in pending.values():
                    if not self.edit_params(a,t):break
                show();return
            a=opts.get(v.get())
            if a and self.edit_params(a,t):show()
        self.button(bar,'Уточнить тип',refine)
        toolsbar=ttk.Frame(t,padding=(8,0));toolsbar.pack(fill='x')
        def from_model():
            mapped={key(m.x,m.y):m for m in work}
            pending=[c for c in allcs+extras if key(c[1],c[2]) not in excluded and (key(c[1],c[2]) not in mapped or not mapped[key(c[1],c[2])].feature.complete)]
            if not pending:messagebox.showinfo('Уточнение из модели','Нет неразобранных элементов или назначенных типов с неполными параметрами.',parent=t);return
            chosen={key((allcs+extras)[int(i)][1],(allcs+extras)[int(i)][2]) for i in tree.selection()}
            targets=[c for c in pending if not chosen or key(c[1],c[2]) in chosen]
            if not targets:messagebox.showinfo('Уточнение из модели','Выберите неразобранные строки или строки с неполными параметрами, либо снимите выделение для обработки всех.',parent=t);return
            fresh,links=self.dk.refresh_review_model()
            proposals=[];unknown=0
            for c in targets:
                options,reason=model_options_for_centre(c,self.circles,self.dk.profiles,fresh,links)
                if options:proposals.append((c,options,reason))
                else:unknown+=1
            if not proposals:messagebox.showinfo('Уточнение из модели','Однозначных или возможных соответствий в модели не найдено. Проверьте геометрию, источник вида и журнал.',parent=t);return
            dlg=tk.Toplevel(t);dlg.title('Уточнение из связанной модели');dlg.geometry('1050x520');dlg.transient(t);dlg.grab_set()
            ttk.Label(dlg,text='Уникальный вариант выбран предварительно. Для неоднозначных строк выберите готовые параметры модели; вводить размеры не нужно. Проверьте соответствие контурам.',wraplength=1000).pack(padx=8,pady=8,anchor='w')
            grid=self.tree(dlg,['X','Y','Вариант из модели','Стандарт','Основание'],[65,65,390,240,230],12);grid.configure(selectmode='browse')
            choice={i:0 for i,(_,a,_) in enumerate(proposals) if len(a)==1}
            sel=tk.StringVar();items_map={}
            rowbar=ttk.Frame(dlg);rowbar.pack(fill='x',padx=8,pady=5)
            combo=ttk.Combobox(rowbar,textvariable=sel,state='readonly',width=100);combo.pack(side='left',fill='x',expand=True)
            def redraw():
                old=grid.selection();rows=[]
                for i,(c,aa,why) in enumerate(proposals):
                    a=aa[choice[i]] if i in choice else None
                    rows.append((i,[f(c[1]),f(c[2]),f'{a.id}: {a.kind}; {a.size}' if a else f'Выберите вариант ({len(aa)})',feature_standard(a) if a else '—',why]))
                self.fill(grid,rows)
                if old:grid.selection_set(old)
            def selected(_=None):
                nonlocal items_map
                ii=grid.selection()
                if not ii:return
                i=int(ii[0]);aa=proposals[i][1];items_map={f'{a.id}: {a.kind}; {a.size} | {feature_standard(a)}':j for j,a in enumerate(aa)}
                combo.configure(values=list(items_map));sel.set(list(items_map)[choice[i]] if i in choice else '')
            def choose():
                ii=grid.selection()
                if not ii or sel.get() not in items_map:return
                choice[int(ii[0])]=items_map[sel.get()];redraw()
            grid.bind('<<TreeviewSelect>>',selected);self.button(rowbar,'Выбрать',choose)
            def apply():
                if not choice:return
                if not messagebox.askyesno('Подтверждение',f'Применить {len(choice)} выбранных соответствий из модели? Неоднозначные без выбора останутся неразобранными.',parent=dlg):return
                assignments=[]
                for i,j in choice.items():
                    c,aa,why=proposals[i];a=aa[j]
                    # Reuse the exact fresh feature for all centres of this type.
                    option=f'{a.id} — {a.kind}: {a.size}';opts[option]=a
                    if not any(x is a for x in self.dfeatures):self.dfeatures.append(a)
                    assignments.append(Mark(a,c[1],c[2],radius=c[3]))
                work[:]=replace_model_assignments(work,assignments)
                type_combo.configure(values=list(opts))
                self.dk.log.append(f'Уточнение из модели: назначено {len(choice)}; без варианта {unknown}; без выбора {len(proposals)-len(choice)}')
                dlg.destroy();t.grab_set();show()
            ttk.Button(dlg,text='Применить выбранные данные',command=lambda:self.safe(apply)).pack(pady=8)
            ttk.Label(dlg,text=f'Без подходящих данных: {unknown}. Эти центры останутся неразобранными.').pack(pady=4)
            dlg.protocol('WM_DELETE_WINDOW',lambda:(dlg.destroy(),t.grab_set()));redraw()
        self.button(toolsbar,'Уточнить из модели',from_model)
        ttk.Label(toolsbar,text='Неразобранные и неполные строки; без выделения — все.').pack(side='left')
        bottom=ttk.Frame(t,padding=8);bottom.pack(fill='x');self.button(bottom,'Добавить центры пазов / вырезов',add_centres)
        info=tk.StringVar();ttk.Label(bottom,textvariable=info).pack(side='left',padx=8)
        def accept():
            if not work:
                messagebox.showwarning('Проверка','Нет назначенных элементов. Используйте «Уточнить из модели».',parent=t);return
            missing,pending=review_pending(work,allcs+extras,excluded)
            if missing:
                unresolved();messagebox.showwarning('Проверка',f'Осталось {len(missing)} неразобранных центров. Они выделены. Нажмите «Уточнить из модели» или явно исключите ложные контуры.',parent=t);return
            if any(not a.provisional for a in pending.values()):
                ks={key(m.x,m.y) for m in work if not m.feature.complete and not m.feature.provisional}
                ids=[str(i) for i,(_,x,y,_,_) in enumerate(allcs+extras) if key(x,y) in ks]
                tree.selection_set(ids)
                if ids:tree.see(ids[0])
                messagebox.showwarning('Проверка',f'Неполные параметры: {len(ks)} центров. Они выделены. Нажмите «Уточнить из модели» или «Уточнить тип» для выделенных строк.',parent=t);return
            if pending and not messagebox.askyesno('Параметры вырезов',f'Подтвердите параметры {len(pending)} типов, распознанных по эскизам. Проверьте глубину, уклон, фаски, резьбу и конечную геометрию.',parent=t):return
            for a in pending.values():a.complete=True
            plan(work,False)
            self.marks=list(work);self.candidates=allcs+extras;self.excluded=excluded;self.dk.log.append(f'Проверка центров: включено {len(work)}, исключено {len(excluded)}, неразобранных 0');self.confirmed=True;self.refresh_preview();t.destroy();self.update_buttons()
        ttk.Button(bottom,text='Подтвердить и сформировать таблицу',command=lambda:self.safe(accept)).pack(side='right');show()
    def values(self):return {k:float(v.get().replace(',','.')) for k,v in self.vars.items()}
    def preview(self):
        if self.frozen_plan is not None:return self.frozen_plan
        a=self.values();numeric=self.mode.get()=='Цифры'
        frame=getattr(self.dk,'frame',None)
        return plan(self.marks,numeric,a['bx'],a['by'],self.down.get(),self.reserved.get(),position=frame.to_sheet if frame else None)
    def effective_mark_font(self):
        return self.mark_font or MarkFont()
    def summary_headers(self):
        numeric=self.mode.get()=='Цифры'
        headers=['Номер','Тип','Размеры, мм','X, мм','Y, мм','Примечание'] if numeric else ['Обозначение','Кол.','Тип','Размеры, мм','Примечание']
        widths=[95,170,370,95,95,250] if numeric else [115,75,170,420,300]
        self.pt.configure(displaycolumns=tuple(str(i) for i in range(len(headers))))
        for i,(name,width) in enumerate(zip(headers,widths)):
            self.pt.heading(str(i),text=name);self.pt.column(str(i),width=width)
    def refresh_preview(self):
        if not hasattr(self,'pt'):return
        self.summary_headers()
        if self.marks:
            try:
                if any(not m.feature.complete for m in self.marks):
                    self.fill(self.pt,[]);self.fill(self.ct,[])
                    self.count.set(f'Кандидатов: {len(self.marks)}. Подтвердите параметры в списке элементов.');self.update_buttons();return
                h,r,labels=self.preview()
                for i in range(6):self.pt.heading(str(i),text=h[i] if i<len(h) else '')
                self.fill(self.pt,[(i,row) for i,row in enumerate(r)])
                if self.dk is not None and hasattr(self.dk,'view_bounds'):
                    ch,cr=self.dk.coordinate_table(labels)
                    for i,title in enumerate(ch):self.ct.heading(str(i),text=title)
                    self.fill(self.ct,[(i,row) for i,row in enumerate(cr)])
                else:self.fill(self.ct,[])
                self.count.set(f'{"Подтверждено" if self.confirmed else "Кандидатов"}: {len(self.marks)} | Типоразмеров: {len({spec_key(m.feature,m.note) for m in self.marks})}')
            except ValueError as e:self.fill(self.pt,[]);self.fill(self.ct,[]);self.count.set(str(e))
        else:self.fill(self.pt,[]);self.fill(self.ct,[]);self.count.set('Нет элементов в таблице')
        self.update_buttons()
    def export(self):
        h,r,_=self.preview();p=filedialog.asksaveasfilename(defaultextension='.csv',filetypes=[('CSV','*.csv')]);
        if p:
            with open(p,'w',encoding='utf-8-sig',newline='') as f0:w=csv.writer(f0,delimiter=';');w.writerow(h);w.writerows(r)
    def write(self):
        if not self.dk or self.written or not self.confirmed:return
        h,r,l=self.preview();a=self.values();font=self.effective_mark_font()
        if not messagebox.askyesno('Маркировка',f'Вставить {len(l)} обозначений вида {self.dk.vn}?\nПроверьте соответствие геометрии. В режиме букв перечислите занятые обозначения на всех листах, включая виды и разрезы. Таблица создаётся отдельно.',parent=self.root):return
        self.dk.write_marks(l,a['bx'],a['by'],self.mode.get()=='Цифры',self.down.get(),font)
        self.frozen_plan=(h,r,l);self.written=True;self.ds.set('Маркировка готова. Нажмите «Вставить таблицу».');self.refresh_preview()
    def table_placement_dialog(self):
        t=tk.Toplevel(self.root);t.title('Положение сводной таблицы');t.transient(self.root);t.grab_set();t.resizable(False,False)
        fr=ttk.Frame(t,padding=12);fr.pack(fill='both',expand=True)
        mode=tk.StringVar(value='auto');x=tk.StringVar(value='20');y=tk.StringVar(value='250');result={'value':None}
        ttk.Label(fr,text='Выберите место вставки таблицы').grid(row=0,column=0,columnspan=3,sticky='w',pady=(0,8))
        ttk.Radiobutton(fr,text='Автоматически — правый верхний угол первого листа',variable=mode,value='auto').grid(row=1,column=0,columnspan=3,sticky='w')
        ttk.Radiobutton(fr,text='Задать координаты верхнего левого угла',variable=mode,value='manual').grid(row=2,column=0,columnspan=3,sticky='w',pady=(5,3))
        ttk.Label(fr,text='X, мм').grid(row=3,column=0,sticky='w');ttk.Entry(fr,textvariable=x,width=12).grid(row=3,column=1,sticky='w',padx=5)
        ttk.Label(fr,text='Y, мм').grid(row=3,column=2,sticky='w');ttk.Entry(fr,textvariable=y,width=12).grid(row=3,column=3,sticky='w',padx=5)
        ttk.Label(fr,text='Координаты задаются в абсолютной СК системного вида: X вправо, Y вверх. Для листов, расположенных справа от первого, укажите глобальную координату X.',wraplength=430).grid(row=4,column=0,columnspan=4,sticky='w',pady=8)
        def accept():
            try:
                if mode.get()=='manual':
                    xx=float(x.get().replace(',','.'));yy=float(y.get().replace(',','.'))
                    if not all(map(lambda z:abs(z)<1e7,(xx,yy))):raise ValueError
                    result['value']=(xx,yy)
                else:result['value']='auto'
            except ValueError:
                messagebox.showerror('Координаты','Введите конечные координаты X и Y в миллиметрах.',parent=t);return
            t.destroy()
        bar=ttk.Frame(fr);bar.grid(row=5,column=0,columnspan=4,sticky='e',pady=(8,0))
        ttk.Button(bar,text='Вставить',command=accept).pack(side='right',padx=(5,0));ttk.Button(bar,text='Отмена',command=t.destroy).pack(side='right')
        self.root.wait_window(t);return result['value']
    def insert_table(self):
        if not self.dk or not self.written or self.table_written:return
        h,r,l=self.frozen_plan;position=self.table_placement_dialog()
        if position is None:return
        mode_text='автоматическое размещение' if position=='auto' else f'координаты X={position[0]:g}; Y={position[1]:g} мм'
        layer_name='HoleTable — таблицы' if self.use_table_layer.get() else None
        if not messagebox.askyesno('Сводная таблица',f'Создать редактируемую сводную таблицу ({len(r)} строк)?\nПоложение: {mode_text}.\nОтдельный слой: {"да" if layer_name else "нет"}.',parent=self.root):return
        if position=='auto':self.dk.write_table(h,r,layer_name=layer_name)
        else:self.dk.write_table(h,r,tx=position[0],ty=position[1],layer_name=layer_name)
        self.table_written=True
        self.ds.set('Сводная таблица вставлена. Проверьте слой и положение; таблицу координат можно вставить отдельно.')
        messagebox.showinfo('Результат','Сводная таблица создана как штатный объект КОМПАС. Подробности назначения слоя — в журнале.')
    def insert_coordinate_table(self):
        if not self.dk or not self.written or self.coord_table_written:return
        h,rows=self.dk.coordinate_table(self.frozen_plan[2])
        left,bottom,right,top=A4_COORD_AREA
        pages=paginate_table_rows(h,rows,right-left,top-bottom)
        layer_name='HoleTable — таблицы' if self.use_table_layer.get() else None
        if not messagebox.askyesno('Таблица координат',f'Создать таблицу координат примерно на {len(pages)} новых листах А4 (книжная ориентация)?\nВсего отверстий: {len(rows)}. На каждом листе будет повторён заголовок. Листы будут добавлены после существующих.',parent=self.root):return
        tables=self.dk.write_coordinate_pages(h,pages,layer_name=layer_name)
        self.coord_table_written=True
        self.ds.set(f'Таблица координат распределена по {len(tables)} последующим листам А4. Сохраните чертёж вручную.')
        messagebox.showinfo('Результат',f'Создано таблиц: {len(tables)}. Добавлены последующие листы А4.')
    def logs(self):
        t=tk.Toplevel(self.root);t.title('Журнал — Hole Table 4.1');t.geometry('950x560')
        text='\n'.join(self.errors+(self.mk.log if self.mk else [])+(self.dk.log if self.dk else [])) or 'Нет записей'
        frame=ttk.Frame(t,padding=8);frame.pack(fill='both',expand=True)
        w=tk.Text(frame,wrap='none',font=('Consolas',10),exportselection=False)
        sy=ttk.Scrollbar(frame,orient='vertical',command=w.yview);sx=ttk.Scrollbar(frame,orient='horizontal',command=w.xview)
        w.configure(yscrollcommand=sy.set,xscrollcommand=sx.set)
        sy.pack(side='right',fill='y');sx.pack(side='bottom',fill='x');w.pack(fill='both',expand=True)
        w.insert('1.0',text);w.configure(state='disabled');w.focus_set()
        status=tk.StringVar(value='Выделите фрагмент мышью или используйте кнопки.')
        def copy_all(event=None):
            t.clipboard_clear();t.clipboard_append(text);status.set('Весь журнал скопирован');return 'break'
        def copy_selected(event=None):
            try:part=w.get('sel.first','sel.last')
            except tk.TclError:return copy_all()
            t.clipboard_clear();t.clipboard_append(part);status.set('Выделенный текст скопирован');return 'break'
        def select_all(event=None):
            w.tag_add('sel','1.0','end-1c');w.mark_set('insert','1.0');w.focus_set();return 'break'
        def save():
            path=filedialog.asksaveasfilename(parent=t,defaultextension='.txt',initialfile='HoleTable_journal.txt',filetypes=[('Текст','*.txt')])
            if path:
                try:Path(path).write_text(text,encoding='utf-8-sig');status.set('Журнал сохранён')
                except OSError as e:messagebox.showerror('Журнал',str(e),parent=t)
        w.bind('<Control-a>',select_all);w.bind('<Control-c>',copy_selected)
        menu=tk.Menu(t,tearoff=False);menu.add_command(label='Копировать',command=copy_selected);menu.add_command(label='Копировать всё',command=copy_all);menu.add_command(label='Выделить всё',command=select_all)
        w.bind('<Button-3>',lambda e:menu.tk_popup(e.x_root,e.y_root))
        bar=ttk.Frame(t,padding=8);bar.pack(fill='x')
        for label,cmd in [('Копировать всё',copy_all),('Копировать выделенное',copy_selected),('Сохранить TXT',save),('Закрыть',t.destroy)]:ttk.Button(bar,text=label,command=cmd).pack(side='left',padx=(0,6))
        ttk.Label(t,textvariable=status).pack(anchor='w',padx=8,pady=(0,8))

if __name__=='__main__':
    root=tk.Tk();App(root);root.mainloop()
