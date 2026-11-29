"""AstraSentinel MK-II: isolated, single-image plate inspection demonstration."""
import queue
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from PIL import Image, ImageDraw, ImageTk
from plate_demo import locate, ocr
from plate_inspection import load_still, synthetic_scene, normalize_candidates, assess
from fictional_ocr_demo import compare_fixture
from manual_inspection import selection_box, compare_selected

BG='#101720'
PANEL='#1a2532'
FG='#e9eff6'
MUTED='#a0afbf'
ACCENT='#59d7b0'


class Inspector:
    def __init__(self, root):
        self.root = root
        self.image = None
        self.candidates = []
        self.synthetic = False
        self.authorized = False
        self.busy = False
        self.closed = False
        self.results = queue.Queue()
        self.preview = None
        self.crop_preview = None
        self.preview_bounds = None
        self.drag_start = None
        self.drag_id = None
        self.manual = False
        root.title('AstraSentinel | MK-II Plate Inspection')
        root.geometry('1150x720')
        root.minsize(900,620)
        root.configure(bg=BG)
        root.protocol('WM_DELETE_WINDOW', self.close)
        self.label(root,'ASTRASENTINEL  /  MK-II',22,ACCENT).pack(anchor='w',padx=18,pady=(12,3))
        self.label(root,'Controlled still-image inspection | No live feed, history or automatic export',10,MUTED).pack(anchor='w',padx=18)
        bar=tk.Frame(root,bg=PANEL)
        bar.pack(fill='x',padx=18,pady=10)
        self.controls=[]
        self.button(bar,'Synthetic fixture',self.fixture)
        self.button(bar,'Open consented image',self.open)
        self.locate_btn=self.button(bar,'Locate candidates',self.locate)
        self.device=tk.StringVar(value='CUDA GPU')
        device=ttk.Combobox(bar,textvariable=self.device,values=('CUDA GPU','CPU'),state='readonly',width=12)
        device.pack(side='left',padx=5)
        self.device_box=device
        self.button(bar,'Clear',self.clear)
        body=tk.Frame(root,bg=BG)
        body.pack(fill='both',expand=True,padx=18,pady=(0,10))
        body.grid_columnconfigure(0,weight=3)
        body.grid_columnconfigure(1,weight=2)
        body.grid_rowconfigure(0,weight=1)
        left=tk.Frame(body,bg=PANEL)
        left.grid(row=0,column=0,sticky='nsew',padx=(0,8))
        right=tk.Frame(body,bg=PANEL)
        right.grid(row=0,column=1,sticky='nsew')
        self.label(left,'SOURCE IMAGE',11,ACCENT).pack(anchor='w',padx=10,pady=8)
        self.source_view=tk.Canvas(left,bg=BG,highlightthickness=0,width=1,height=1,cursor='crosshair')
        self.source_view.pack(fill='both',expand=True,padx=10,pady=(0,10))
        self.label(left,'Drag a rectangle over one region to inspect original pixels.',9,MUTED).pack(anchor='w',padx=10,pady=(0,5))
        self.label(right,'CANDIDATE INSPECTION',11,ACCENT).pack(anchor='w',padx=10,pady=8)
        self.choice=ttk.Combobox(right,state='disabled')
        self.choice.pack(fill='x',padx=10)
        self.choice.bind('<<ComboboxSelected>>',lambda _:self.select())
        self.crop_view=tk.Label(right,bg=BG,fg=MUTED,text='No candidate')
        self.crop_view.pack(fill='x',padx=10,pady=8)
        self.quality=self.label(right,'No quality result',10)
        self.quality.config(wraplength=360)
        self.quality.pack(fill='x',padx=10,pady=5)
        action=tk.Frame(right,bg=PANEL)
        action.pack(fill='x',padx=5)
        self.ocr_btn=self.button(action,'Read selected crop (OCR)',self.recognize)
        self.compare_btn=self.button(action,'Compare OCR',self.compare)
        self.ocr_text=self.label(right,'No OCR result',12,ACCENT)
        self.ocr_text.config(wraplength=360)
        self.ocr_text.pack(fill='x',padx=10,pady=10)
        self.status=self.label(root,'Ready',10,MUTED)
        self.status.config(wraplength=1050)
        self.status.pack(fill='x',padx=18,pady=(0,12))
        self.source_view.bind('<Configure>',lambda _: self.draw_source())
        self.source_view.bind('<ButtonPress-1>',self.begin_selection)
        self.source_view.bind('<B1-Motion>',self.move_selection)
        self.source_view.bind('<ButtonRelease-1>',self.end_selection)
        self.update_controls()
        root.after(50,self.poll)

    def label(self,parent,text,size=10,color=FG):
        return tk.Label(parent,text=text,bg=parent.cget('bg'),fg=color,font=('Segoe UI',size),anchor='w',justify='left')

    def button(self,parent,text,command):
        b=tk.Button(parent,text=text,command=command,bg='#344456',fg=FG,relief='flat',padx=8,pady=6)
        b.pack(side='left',padx=5,pady=5)
        self.controls.append(b)
        return b

    def update_controls(self):
        for b in self.controls:
            b.config(state='disabled' if self.busy else 'normal')
        self.device_box.config(state='disabled' if self.busy else 'readonly')
        self.locate_btn.config(state='normal' if self.image is not None and not self.busy else 'disabled')
        self.choice.config(state='readonly' if self.candidates and not self.busy else 'disabled')
        idx=self.choice.current()
        eligible=False
        if self.image is not None and 0 <= idx < len(self.candidates):
            eligible=assess(self.image,self.candidates[idx][0]).eligible
        self.ocr_btn.config(state='normal' if eligible and not self.busy else 'disabled')
        self.compare_btn.config(state='normal' if eligible and self.authorized and not self.busy and (self.manual or self.synthetic) else 'disabled')

    def clear(self):
        self.image=None
        self.candidates=[]
        self.authorized=False
        self.synthetic=False
        self.choice['values']=()
        self.choice.set('')
        self.manual=False
        self.draw_source()
        self.crop_view.config(image='',text='No candidate')
        self.preview=self.crop_preview=None
        self.quality.config(text='No quality result')
        self.ocr_text.config(text='No OCR result')
        self.status.config(text='Cleared')
        self.update_controls()

    def fixture(self):
        self.clear()
        self.image,box=synthetic_scene()
        self.synthetic=True
        self.authorized=True
        self.set_candidates([(box,None)])
        self.status.config(text='Synthetic ground-truth crop loaded. This does not validate localization.')

    def open(self):
        if not messagebox.askyesno('Controlled test only','Do you have permission to inspect this single still image? Do not use public surveillance footage or unrelated vehicles.'):
            return
        path=filedialog.askopenfilename(filetypes=[('Still images','*.jpg *.jpeg *.png')])
        if not path:
            return
        try:
            image=load_still(path,authorized=True)
        except Exception as exc:
            messagebox.showerror('Image rejected',str(exc))
            return
        self.clear()
        self.image=image
        self.authorized=True
        self.draw_source()
        self.status.config(text='Consented still loaded. Drag a rectangle over one region to inspect.')
        self.update_controls()

    def draw_source(self):
        if self.closed:
            return
        canvas=self.source_view
        canvas.delete('all')
        self.drag_start=self.drag_id=None
        self.preview_bounds=None
        w,h=canvas.winfo_width(),canvas.winfo_height()
        if self.image is None:
            canvas.create_text(w//2,h//2,text='Load a test image',fill=MUTED)
            return
        if w<20 or h<20:
            return
        source=self.image.copy()
        source.thumbnail((w-6,h-6),Image.Resampling.LANCZOS)
        sx,sy=source.width/self.image.width,source.height/self.image.height
        x,y=(w-source.width)//2,(h-source.height)//2
        self.preview_bounds=(x,y,source.width,source.height)
        self.preview=ImageTk.PhotoImage(source)
        canvas.create_image(x,y,image=self.preview,anchor='nw')
        idx=self.choice.current()
        for i,(box,score) in enumerate(self.candidates):
            x1,y1,x2,y2=box
            canvas.create_rectangle(x+x1*sx,y+y1*sy,x+x2*sx,y+y2*sy,
                                    outline=ACCENT if i==idx else '#ffc582',width=3)

    def begin_selection(self,event):
        if self.busy or not self.authorized or self.preview_bounds is None:
            return
        x,y,w,h=self.preview_bounds
        if not (x<=event.x<x+w and y<=event.y<y+h):
            return
        self.drag_start=(event.x,event.y)
        self.drag_id=self.source_view.create_rectangle(event.x,event.y,event.x,event.y,
                                                       outline=ACCENT,dash=(5,3),width=2)

    def move_selection(self,event):
        if self.drag_start is not None:
            x,y,w,h=self.preview_bounds
            self.source_view.coords(self.drag_id,*self.drag_start,
                                    min(x+w,max(x,event.x)),min(y+h,max(y,event.y)))

    def end_selection(self,event):
        if self.drag_start is None:
            return
        start=self.drag_start
        self.drag_start=None
        self.source_view.delete(self.drag_id)
        self.drag_id=None
        if self.busy or not self.authorized or self.image is None:
            return
        box=selection_box(start,(event.x,event.y),self.preview_bounds,self.image.size)
        if box is None:
            self.status.config(text='Drag a larger rectangle within the image.')
            return
        self.manual=True
        self.set_candidates([(box,None)])
        self.status.config(text='Manual region selected. Review quality before reading.')

    def set_candidates(self,candidates):
        self.candidates=normalize_candidates(self.image,candidates)
        self.choice['values']=[f'Candidate {i+1} | '+(('manual region' if self.manual else 'known fixture') if score is None else f'{score:.1%} model score') for i,(_,score) in enumerate(self.candidates)]
        if self.candidates:
            self.choice.current(0)
            self.select()
        else:
            self.choice.set('')
            self.crop_view.config(image='',text='No candidate')
            self.crop_preview=None
            self.quality.config(text='No quality result')
            self.ocr_text.config(text='No OCR result')
            self.draw_source()
        self.update_controls()

    def select(self):
        idx=self.choice.current()
        if not 0 <= idx < len(self.candidates):
            return
        box,score=self.candidates[idx]
        q=assess(self.image,box)
        crop=self.image.crop(box)
        crop.thumbnail((350,180),Image.Resampling.LANCZOS)
        self.crop_preview=ImageTk.PhotoImage(crop)
        self.crop_view.config(image=self.crop_preview,text='')
        self.quality.config(text=f'Original crop: {q.width} x {q.height} px\nContrast: {q.contrast:.1f} | Mean light: {q.brightness:.1f}\nEdge detail: {q.sharpness:.1f}\n'+('Quality screen passed (heuristic)' if q.eligible else 'OCR blocked: '+', '.join(q.issues)))
        self.ocr_text.config(text='No OCR result')
        self.draw_source()
        self.update_controls()

    def run_job(self,kind,fn):
        if self.busy or not self.authorized:
            return
        self.busy=True
        self.update_controls()
        self.status.config(text='Working: '+kind+' (local processing)')
        def worker():
            try: self.results.put((kind,fn(),None))
            except Exception as exc: self.results.put((kind,None,f'{type(exc).__name__}: {exc}'))
        threading.Thread(target=worker,daemon=True).start()

    def locate(self):
        if self.image is None or not self.authorized:
            return
        self.manual=False
        image=self.image
        device='0' if self.device.get()=='CUDA GPU' else 'cpu'
        self.run_job('Localization',lambda:locate(image,device))

    def recognize(self):
        idx=self.choice.current()
        if self.image is None or not 0 <= idx < len(self.candidates):
            return
        box,_=self.candidates[idx]
        if not assess(self.image,box).eligible:
            return
        self.ocr_text.config(text='No OCR result')
        crop=self.image.crop(box)
        self.run_job('OCR',lambda:ocr(crop))

    def compare(self):
        idx=self.choice.current()
        if self.busy or not self.authorized or self.image is None or not 0<=idx<len(self.candidates):
            return
        if not (self.manual or self.synthetic):
            return
        box,_=self.candidates[idx]
        if not assess(self.image,box).eligible:
            return
        cpu=self.device.get()=='CPU'
        if self.synthetic and not self.manual:
            self.run_job('Fictional comparison',lambda:compare_fixture(cpu))
        else:
            crop=self.image.crop(box)
            self.run_job('Manual comparison',lambda:compare_selected(crop,cpu))

    def poll(self):
        if self.closed:
            return
        try:
            kind,value,error=self.results.get_nowait()
        except queue.Empty:
            self.root.after(50,self.poll)
            return
        self.busy=False
        if error:
            self.status.config(text=kind+' failed: '+error[:300])
        elif kind=='Localization':
            self.set_candidates(value)
            self.status.config(text=f'Experimental localization: {len(self.candidates)} candidate(s). Drag a rectangle to inspect manually.')
        elif kind=='Fictional comparison':
            self.ocr_text.config(text=value)
            self.status.config(text='Built-in fictional fixture comparison complete. Known crop, not automatic localization.')
        elif kind=='Manual comparison':
            self.ocr_text.config(text=value)
            self.status.config(text='Manual crop OCR complete. Unverified readings; not automatic localization.')
        else:
            text,score=value
            self.ocr_text.config(text='Unreadable / low confidence' if text is None else f'Unverified OCR: {text}\nMinimum word score: {score:.1f}/100')
            self.status.config(text='OCR complete. Result is a candidate, not a verified registration.')
        self.update_controls()
        self.root.after(50,self.poll)

    def close(self):
        self.closed=True
        self.root.destroy()


if __name__=='__main__':
    root=tk.Tk()
    Inspector(root)
    root.mainloop()
