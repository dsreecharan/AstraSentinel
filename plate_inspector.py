"""AstraSentinel MK-II: isolated, single-image plate inspection demonstration."""
import queue
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from PIL import Image, ImageDraw, ImageTk
from plate_demo import locate, ocr
from plate_inspection import load_still, synthetic_scene, normalize_candidates, assess
from fictional_ocr_demo import compare_fixture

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
        self.source_view=tk.Label(left,bg=BG,fg=MUTED,text='Load a test image')
        self.source_view.pack(fill='both',expand=True,padx=10,pady=(0,10))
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
        self.compare_btn=self.button(action,'Compare fictional OCR',self.compare)
        self.ocr_text=self.label(right,'No OCR result',12,ACCENT)
        self.ocr_text.config(wraplength=360)
        self.ocr_text.pack(fill='x',padx=10,pady=10)
        self.status=self.label(root,'Ready',10,MUTED)
        self.status.config(wraplength=1050)
        self.status.pack(fill='x',padx=18,pady=(0,12))
        self.source_view.bind('<Configure>',lambda _: self.draw_source())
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
        self.compare_btn.config(state='normal' if self.synthetic and self.authorized and not self.busy else 'disabled')

    def clear(self):
        self.image=None
        self.candidates=[]
        self.authorized=False
        self.synthetic=False
        self.choice['values']=()
        self.choice.set('')
        self.source_view.config(image='',text='Load a test image')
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
        self.status.config(text='Consented test still loaded. Run experimental localization.')
        self.update_controls()

    def draw_source(self):
        if self.image is None or self.closed:
            return
        w,h=self.source_view.winfo_width(),self.source_view.winfo_height()
        if w<20 or h<20:
            return
        # Draw on a scaled preview; original pixels remain unchanged for inspection.
        source=self.image.copy()
        source.thumbnail((w-6,h-6),Image.Resampling.LANCZOS)
        sx,sy=source.width/self.image.width,source.height/self.image.height
        draw=ImageDraw.Draw(source)
        idx=self.choice.current()
        for i,(box,score) in enumerate(self.candidates):
            x1,y1,x2,y2=box
            draw.rectangle((x1*sx,y1*sy,x2*sx,y2*sy),outline=ACCENT if i==idx else '#ffc582',width=3)
        self.preview=ImageTk.PhotoImage(source)
        self.source_view.config(image=self.preview,text='')

    def set_candidates(self,candidates):
        self.candidates=normalize_candidates(self.image,candidates)
        self.choice['values']=[f'Candidate {i+1} | '+('known fixture' if score is None else f'{score:.1%} model score') for i,(_,score) in enumerate(self.candidates)]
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
        if not self.synthetic or not self.authorized or self.busy:
            return
        # Worker regenerates its own fixed fictional fixture; no user pixels are sent.
        self.fixture()
        cpu=self.device.get()=='CPU'
        self.run_job('Fictional comparison',lambda:compare_fixture(cpu))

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
            self.status.config(text=f'Experimental localization: {len(self.candidates)} candidate(s). Review manually.')
        elif kind=='Fictional comparison':
            self.ocr_text.config(text=value)
            self.status.config(text='Built-in fictional fixture comparison complete. Known crop, not automatic localization.')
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
