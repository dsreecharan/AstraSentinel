"""Single-window video + object detection console. No drone control or telemetry."""
import ipaddress
import time
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from PIL import Image, ImageTk
from integrated_feed import Feed, WIDTH, HEIGHT, URL, DIAGNOSTIC_FILE
from integrated_server import Server, listening, local_ips
from integrated_detection import Detector, Settings, counts, ROAD_CLASSES
from perception_profiles import PROFILE_OPTIONS, WORLD_PROFILE, FUSION_PROFILE, WORLD_MODEL, model_for_profile
from custom_vehicle_onnx import CUSTOM_MODEL
from inline_observations import frame_text, session_text
from session_counter import SessionCounter
from session_reporting import ReportRecorder
from session_archive import SessionArchive
from recording_status import recording_note
from florence_overlay import ContextWorker, visible as florence_visible, render_sample
from preview_layout import fit_video_size, use_combined_sample, split_recording_note
from time_watermark import preview_lines
from live_target_test import TargetWorker, target_current

BG='#101720'; PANEL='#1a2532'; LINE='#344456'; FG='#e9eff6'; MUTED='#a0afbf'; ACCENT='#59d7b0'; WARN='#ffc582'

def valid_result(raw, result, now):
    return (result is not None and raw[0]=='Live' and raw[2] is not None
            and raw[4]==result.attempt and raw[2].sequence>=result.sequence
            and 0<=now-result.received<=1.0)

class Console:
    record_label='Record CSV'
    recorder_factory=ReportRecorder
    context_worker_factory=ContextWorker
    def __init__(self, root, feed=None, server=None, detector=None):
        self.root=root; self.feed=feed or Feed(); self.server=server or Server()
        self.detector=detector or Detector(self.feed)
        self.closed=False; self.port=False; self.last_check=-10; self.check_busy=False
        self.full_window=None; self.full_canvas=None; self.photo=None; self.render_key=None; self.displayed=None
        self.diagnostics_open=False
        self.watermark_key=None
        self.last_logs=None; self.last_table=None; self.last_log_time=0; self.last_ai_error=None
        self.context_worker=self.context_worker_factory(self.feed,self.detector)
        self.combined_key=None; self.combined_image=None
        self.target_worker=TargetWorker(self.feed,self.detector)
        self.session=SessionCounter()
        self.recorder=self.recorder_factory()
        self.archive=None
        self.archive_error=''
        self.last_recorded_archive=None
        root.title('AstraSentinel | Operations Console'); root.configure(bg=BG)
        root.geometry(f'{min(1420,root.winfo_screenwidth()-50)}x{min(850,root.winfo_screenheight()-90)}')
        root.minsize(980,620); root.protocol('WM_DELETE_WINDOW',self.close)
        root.bind('<F11>', self.fullscreen); root.bind('<Escape>',self.exit_fullscreen)
        style=ttk.Style(root); style.theme_use('clam')
        style.configure('TCombobox',fieldbackground=PANEL,background=LINE,foreground=FG,arrowcolor=FG)
        style.map('TCombobox',fieldbackground=[('readonly',PANEL)],foreground=[('readonly',FG)])
        style.configure('Treeview',background=BG,fieldbackground=BG,foreground=FG,rowheight=23)
        style.configure('Treeview.Heading',background=LINE,foreground=FG)
        head=tk.Frame(root,bg=BG); head.pack(fill='x',padx=18,pady=(12,10))
        self.label(head,'ASTRASENTINEL',22,FG,True).pack(side='left')
        self.label(head,'  /  OPERATIONS CONSOLE',10).pack(side='left')
        self.badge=self.label(head,'IDLE',12,ACCENT,True); self.badge.pack(side='right')
        body=tk.Frame(root,bg=BG); body.pack(fill='both',expand=True,padx=18,pady=(0,8))
        body.grid_rowconfigure(0,weight=1); body.grid_columnconfigure(1,weight=1)
        left=tk.Frame(body,bg=PANEL,width=235); left.grid(row=0,column=0,sticky='nsw',padx=(0,10)); left.pack_propagate(False)
        center=tk.Frame(body,bg=BG); center.grid(row=0,column=1,sticky='nsew')
        right=tk.Frame(body,bg=PANEL,width=255); right.grid(row=0,column=2,sticky='nse',padx=(10,0)); right.pack_propagate(False)
        self.section(left,'01  /  CONNECTION')
        self.server_status=self.label(left,'Server: checking',9); self.server_status.pack(anchor='w',padx=12)
        self.start_server=self.button(left,'Start server',self.on_server); self.start_server.pack(fill='x',padx=12,pady=(5,3))
        self.stop_server=self.button(left,'Stop owned server',self.on_stop_server); self.stop_server.pack(fill='x',padx=12)
        self.ip=tk.StringVar(); self.publish=tk.StringVar(); self.ipbox=self.combo(left,'PC HOTSPOT IPv4',self.ip,[],editable=True)
        self.ip.trace_add('write',self.url_changed)
        self.button(left,'Refresh IP addresses',self.refresh_ips).pack(fill='x',padx=12,pady=4)
        self.label(left,'DJI GO 4 PUBLISH URL',9,MUTED,True).pack(anchor='w',padx=12,pady=(8,3))
        tk.Entry(left,textvariable=self.publish,state='readonly',readonlybackground=BG,fg=FG,relief='flat',font=('Consolas',9)).pack(fill='x',padx=12,ipady=5)
        self.button(left,'Copy publishing URL',self.copy_url).pack(fill='x',padx=12,pady=4)
        self.mode=tk.StringVar(value='Low latency'); self.combo(left,'DECODER MODE',self.mode,['Low latency','Compatibility'])
        self.connect_btn=self.button(left,'Connect video',self.connect,True); self.connect_btn.pack(fill='x',padx=12,pady=(8,3))
        self.disconnect_btn=self.button(left,'Disconnect video',self.disconnect); self.disconnect_btn.pack(fill='x',padx=12)
        self.section(left,'02  /  VIEW TOOLS')
        self.button(left,'Save displayed snapshot',self.save).pack(fill='x',padx=12,pady=(0,4))
        self.button(left,'Feed fullscreen  F11',self.fullscreen).pack(fill='x',padx=12)
        self.section(left,'03  /  RECORDING')
        self.record_btn=self.button(left,self.record_label,self.toggle_recording,True); self.record_btn.pack(fill='x',padx=12,pady=(0,3))
        self.record_note=self.label(left,'Connect video to record',9); self.record_note.pack(fill='x',padx=12)
        self.record_note.configure(wraplength=208)
        self.section(left,'04  /  PLATE MASK PREVIEW')
        self.florence_toggle=self.button(left,'Start Florence-2',self.toggle_florence); self.florence_toggle.pack(fill='x',padx=12,pady=(0,3))
        self.florence_note=self.label(left,'Stopped',9,'#c084fc'); self.florence_note.pack(fill='x',padx=12)
        self.florence_note.configure(wraplength=208)
        self.label(left,'Monitoring only.\nPilot with RC / DJI GO 4.',9).pack(side='bottom',anchor='w',padx=12,pady=10)
        top=tk.Frame(center,bg=PANEL); top.pack(fill='x')
        self.view=tk.StringVar(value='AI overlay')
        for choice in ('Raw video','AI overlay','Combined sample'):
            tk.Radiobutton(top,text=choice,value=choice,variable=self.view,command=self.change_view,bg=PANEL,fg=FG,selectcolor=LINE,activebackground=PANEL,activeforeground=FG,indicatoron=False,bd=0,padx=12,pady=8).pack(side='left',padx=3,pady=4)
        self.view_note=self.label(top,'WAITING',9,ACCENT,True); self.view_note.pack(side='right',padx=10)
        self.canvas=tk.Canvas(center,bg='#090e15',highlightthickness=0,width=1,height=1); self.canvas.pack(fill='both',expand=True)
        self.canvas.bind('<Double-Button-1>',self.fullscreen)
        self.detail=self.label(center,'Waiting for drone stream',9); self.detail.pack(fill='x',pady=5)
        metrics=tk.Frame(center,bg=BG); metrics.pack(fill='x',pady=(0,7)); self.metrics={}
        for i,key in enumerate(('DECODE FPS','AI FPS','AI WORK ms','LOCAL AGE','OBJECTS')):
            metrics.grid_columnconfigure(i,weight=1,uniform='metric'); cell=tk.Frame(metrics,bg=PANEL); cell.grid(row=0,column=i,sticky='nsew',padx=(0,4))
            self.label(cell,key,8).pack(anchor='w',padx=7,pady=(5,0)); self.metrics[key]=self.label(cell,'—',15,FG,True); self.metrics[key].pack(anchor='w',padx=7,pady=(0,5))
        observations=tk.Frame(center,bg=PANEL); observations.pack(fill='x',pady=(0,5))
        self.frame_observations=self.label(observations,'Frame observations | Waiting for AI',9); self.frame_observations.pack(fill='x',padx=8,pady=(4,1))
        self.session_observations=self.label(observations,'Session totals | Waiting for video',9,FG); self.session_observations.pack(fill='x',padx=8,pady=(1,4))
        path_bar=tk.Frame(center,bg=PANEL); path_bar.pack(fill='x',pady=(0,3))
        self.label(path_bar,'Storage',8).pack(side='left',padx=6)
        self.record_path=tk.StringVar(value='')
        tk.Entry(path_bar,textvariable=self.record_path,state='readonly',readonlybackground=PANEL,fg=MUTED,relief='flat',font=('Consolas',8),width=1).pack(side='left',fill='x',expand=True,padx=(0,5),ipady=2)
        logs_head=tk.Frame(center,bg=PANEL); logs_head.pack(fill='x'); self.label(logs_head,'DIAGNOSTICS',9,ACCENT,True).pack(side='left',padx=9)
        self.button(logs_head,'Copy',self.copy_logs).pack(side='right',padx=4,pady=2)
        self.diag_btn=self.button(logs_head,'Show logs',self.toggle_diagnostics); self.diag_btn.pack(side='right',padx=4,pady=2)
        self.log_text=tk.Text(center,height=4,bg=PANEL,fg=MUTED,font=('Consolas',9),relief='flat',state='disabled',wrap='word')
        self.section(right,'05  /  AI PERCEPTION')
        self.model=tk.StringVar(value='yolo11s.pt'); self.device=tk.StringVar(value='CUDA GPU'); self.category=tk.StringVar(value='People + vehicles')
        self.imgsz=tk.StringVar(value='960'); self.conf=tk.StringVar(value='0.30'); self.fps=tk.StringVar(value='30'); self.precision=tk.StringVar(value='FP32')
        self.fields=[self.combo(right,'MODEL',self.model,['yolo11n.pt','yolo11s.pt','yolo11m.pt','yolo11l.pt','yolo11x.pt','yolov8n.pt',CUSTOM_MODEL]),self.combo(right,'COMPUTE',self.device,['CUDA GPU','Auto','CPU']),self.combo(right,'CLASSES',self.category,PROFILE_OPTIONS)]
        self.category.trace_add('write', self.sync_profile)
        self.fields[0].bind('<<ComboboxSelected>>',self.on_model_selected)
        self.plate_mode=tk.StringVar(value='Off')
        self.plate_mode_box=self.combo(right,'LIVE TEST TARGET',self.plate_mode,['Off','Fictional marker test'])
        self.plate_mode_box.bind('<<ComboboxSelected>>',lambda _:self.change_target_mode())
        self.target_note=self.label(right,'Off',8,MUTED); self.target_note.configure(wraplength=225)
        self.target_note.pack(fill='x',padx=12,pady=(3,2))
        pair=tk.Frame(right,bg=PANEL); pair.pack(fill='x',padx=6)
        a=tk.Frame(pair,bg=PANEL); a.pack(side='left',fill='x',expand=True); b=tk.Frame(pair,bg=PANEL); b.pack(side='left',fill='x',expand=True)
        self.fields.extend([self.combo(a,'SIZE',self.imgsz,['640','960','1280'],width=6),self.combo(b,'FPS CAP',self.fps,['5','10','15','30'],width=6),self.combo(a,'CONFIDENCE',self.conf,['0.15','0.20','0.25','0.30','0.35','0.50','0.65'],width=6),self.combo(b,'PRECISION',self.precision,['FP32','FP16'],width=6)])
        self.ai_start=self.button(right,'Start AI detection',self.start_ai,True); self.ai_start.pack(fill='x',padx=12,pady=(9,4))
        self.ai_stop=self.button(right,'Stop AI',self.stop_ai); self.ai_stop.pack(fill='x',padx=12)
        self.ai_status=self.label(right,'Idle',9,ACCENT,True); self.ai_status.config(wraplength=226); self.ai_status.pack(anchor='w',padx=12,pady=(5,0))
        self.ai_device=self.label(right,'Device: —',9); self.ai_device.config(wraplength=226); self.ai_device.pack(anchor='w',padx=12)
        self.section(right,'06  /  FRAME DETECTIONS')
        self.summary=self.label(right,'No current detections',9,FG,True); self.summary.config(wraplength=230); self.summary.pack(anchor='w',padx=12,pady=(0,4))
        table_frame=tk.Frame(right,bg=PANEL); table_frame.pack(fill='both',expand=True,padx=12,pady=(0,8))
        self.table=ttk.Treeview(table_frame,columns=('class','count','conf'),show='headings',height=4)
        for name,title,width in [('class','Class',85),('count','Count',45),('conf','Top %',55)]: self.table.heading(name,text=title); self.table.column(name,width=width,anchor='w',stretch=True)
        sb=ttk.Scrollbar(table_frame,orient='vertical',command=self.table.yview); self.table.configure(yscrollcommand=sb.set); sb.pack(side='right',fill='y'); self.table.pack(side='left',fill='both',expand=True)
        self.label(root,'LOCAL RTMP  •  1280 × 720  •  Anonymous object detection  •  No GPS or flight control  •  Frame age is local, not end-to-end latency',9).pack(fill='x',padx=18,pady=(0,7))
        self.refresh_ips(); self.tick()
    def label(self,p,text,size=10,color=MUTED,bold=False): return tk.Label(p,text=text,bg=p.cget('bg'),fg=color,font=('Segoe UI',size,'bold' if bold else 'normal'),justify='left',anchor='w')
    def button(self,p,text,cmd,primary=False): return tk.Button(p,text=text,command=cmd,bg=ACCENT if primary else LINE,fg=BG if primary else FG,activebackground=ACCENT,activeforeground=BG,relief='flat',bd=0,pady=5,font=('Segoe UI',9,'bold'),cursor='hand2')
    def section(self,p,text): self.label(p,text,10,ACCENT,True).pack(anchor='w',padx=12,pady=(11,5))
    def combo(self,p,label,var,values,editable=False,width=18):
        self.label(p,label,8,MUTED,True).pack(anchor='w',padx=12,pady=(5,2)); c=ttk.Combobox(p,textvariable=var,values=values,state='normal' if editable else 'readonly',width=width); c.pack(fill='x',padx=12); return c
    def change_target_mode(self):
        if self.model.get()==CUSTOM_MODEL:
            self.stop_target(); return
        if self.plate_mode.get()=='Off':
            self.target_worker.stop()
            return
        if not messagebox.askyesno('Controlled target test','Use only the printed fictional test marker in a controlled area. No registration recognition or collection is performed.',parent=self.root):
            self.plate_mode.set('Off')
            return
        if not self.target_worker.start():
            self.plate_mode.set('Off')
            return
        self.view.set('Combined sample'); self.render_key=None
    def stop_target(self):
        self.plate_mode.set('Off')
        self.target_worker.stop()
    def toggle_florence(self):
        _,_,active=self.context_worker.snapshot()
        if active: self.stop_florence()
        else: self.start_florence()
    def start_florence(self):
        if self.model.get()==CUSTOM_MODEL: return
        # Background inference must never change the operator's live view.
        self.context_worker.start()
    def stop_florence(self):
        self.context_worker.stop()
        self.combined_key=None; self.combined_image=None
        if self.view.get()=='Combined sample':
            self.view.set('AI overlay'); self.render_key=None
    def begin_archive(self):
        self.archive=None
        self.archive_error=''
        self.recorder=self.recorder_factory()
        try:
            self.archive=SessionArchive(self.session,recorder_factory=self.recorder_factory)
            self.recorder=self.archive.recorder
        except OSError as exc:
            self.archive_error='Could not create session folder: '+str(exc)
            self.server.log(self.archive_error)
    def finish_archive(self,now,reason):
        self.session.finish(now,reason)
        if self.archive is not None and self.archive.session_id==self.session.session_id and not self.archive.finished:
            try:
                self.archive.finish(self.session,now)
            except (OSError,ValueError,RuntimeError) as exc:
                self.archive_error='Could not finalize archive: '+str(exc)
                self.server.log(self.archive_error)
    def toggle_recording(self):
        parent=self.root
        if self.recorder.active:
            self.recorder.stop(self.session,time.monotonic()); return
        if not self.session.active or self.archive is None:
            messagebox.showinfo(self.record_label,self.archive_error or 'Connect fresh video first.',parent=parent); return
        try:
            self.recorder.start(self.session,time.monotonic(),self.archive.path)
            self.last_recorded_archive=self.archive
        except (OSError,ValueError,RuntimeError) as exc:
            messagebox.showerror(self.record_label,str(exc),parent=parent)
    def update_record_controls(self,live):
        rec=self.recorder
        busy=bool(rec.worker and rec.worker.is_alive())
        self.record_btn.configure(text='Stop recording' if rec.active else self.record_label,
                                  bg=WARN if rec.active else ACCENT,
                                  state='normal' if rec.active or (live and self.session.active and self.archive is not None and not busy) else 'disabled')
        note,path=split_recording_note(recording_note(self.archive,self.last_recorded_archive,live,self.archive_error))
        if self.record_note.cget('text')!=note:
            self.record_note.configure(text=note)
        if self.record_path.get()!=path:
            self.record_path.set(path)
    def refresh_ips(self):
        ips=local_ips(); self.ipbox['values']=ips
        if ips and self.ip.get() not in ips: self.ip.set(ips[0])
    def url_changed(self,*_):
        try:
            ip=ipaddress.IPv4Address(self.ip.get().strip()); self.publish.set('' if ip.is_loopback or ip.is_unspecified or ip.is_multicast or ip.is_link_local else f'rtmp://{ip}:1935/live/drone')
        except ValueError: self.publish.set('')
    def copy_url(self):
        if not self.publish.get(): messagebox.showwarning('Hotspot address','Select or enter your PC hotspot IPv4 address.'); return
        self.root.clipboard_clear(); self.root.clipboard_append(self.publish.get())
    def on_server(self): self.server.start(); self.last_check=-10
    def on_stop_server(self): self.disconnect(); self.server.stop(); self.last_check=-10
    def connect(self): self.feed.start(URL,self.mode.get()=='Low latency')
    def disconnect(self):
        self.finish_archive(time.monotonic(),'Disconnected by operator')
        self.stop_florence(); self.stop_target()
        self.detector.stop(); self.feed.stop()
    def on_model_selected(self,event=None):
        if self.model.get()==CUSTOM_MODEL:
            self.stop_florence(); self.stop_target()
            self.category.set('People + vehicles'); self.device.set('CPU'); self.precision.set('FP32'); self.fps.set('5'); self.imgsz.set('608')
            self.view.set('AI overlay'); self.displayed=None; self.render_key=None
        elif self.imgsz.get()=='608':
            self.imgsz.set('640')
    def sync_profile(self,*_):
        self.model.set(model_for_profile(self.model.get(), self.category.get()))
        if self.category.get()==WORLD_PROFILE:
            self.imgsz.set('640'); self.fps.set('5'); self.precision.set('FP32')
        elif self.category.get()==FUSION_PROFILE:
            self.imgsz.set('960'); self.fps.set('15'); self.precision.set('FP32')
    def start_ai(self):
        if self.precision.get()=='FP16' and self.device.get()=='CPU': messagebox.showwarning('Precision','FP16 requires CUDA. Select FP32 for CPU.'); return
        self.view.set('AI overlay'); self.last_ai_error=None
        self.detector.start(Settings(self.model.get(),self.device.get(),float(self.conf.get()),int(self.imgsz.get()),int(self.fps.get()),self.category.get(),self.precision.get()=='FP16'))
    def stop_ai(self): self.stop_florence(); self.stop_target(); self.detector.stop()
    def change_view(self): self.render_key=None
    def save(self):
        if self.model.get()==CUSTOM_MODEL:
            messagebox.showinfo('Redaction preview','Experimental redaction preview is not an anonymization guarantee; snapshot export is disabled in this mode.',parent=self.root); return
        item=self.displayed
        if item is None: return
        img=item[1]; path=filedialog.asksaveasfilename(defaultextension='.png',filetypes=[('PNG','*.png')],initialfile=time.strftime('flight_%Y%m%d_%H%M%S.png'))
        if path:
            try: img.save(path); self.server.log('Snapshot saved: '+path)
            except OSError as exc: messagebox.showerror('Snapshot failed',str(exc))
    def copy_logs(self):
        try: text=DIAGNOSTIC_FILE.read_text(encoding='utf-8',errors='replace')[-60000:]
        except OSError: text=''
        status,device,_=self.detector.snapshot(); self.root.clipboard_clear(); self.root.clipboard_append(text+'\nAI: '+status+' | '+device)
    def toggle_diagnostics(self):
        self.diagnostics_open=not self.diagnostics_open
        if self.diagnostics_open:
            self.log_text.pack(fill='x')
        else:
            self.log_text.pack_forget()
        self.diag_btn.configure(text='Hide logs' if self.diagnostics_open else 'Show logs')
    def fullscreen(self,event=None):
        if self.full_window is not None:
            self.exit_fullscreen()
            return 'break'
        window=tk.Toplevel(self.root,bg='#090e15')
        window.title('AstraSentinel | Feed fullscreen')
        window.attributes('-fullscreen',True)
        window.protocol('WM_DELETE_WINDOW',self.exit_fullscreen)
        window.bind('<Escape>',self.exit_fullscreen)
        window.bind('<F11>',self.fullscreen)
        self.full_window=window
        self.full_canvas=tk.Canvas(window,bg='#090e15',highlightthickness=0,width=1,height=1)
        self.full_canvas.pack(fill='both',expand=True)
        self.full_canvas.bind('<Double-Button-1>',self.fullscreen)
        self.full_canvas.focus_set()
        self.render_key=None
        return 'break'
    def exit_fullscreen(self,event=None):
        if self.full_window is not None:
            window=self.full_window
            self.full_window=None; self.full_canvas=None
            window.destroy()
            self.render_key=None
            self.root.focus_set()
        return 'break'
    def draw_watermark(self,target,size,item):
        lines=preview_lines(self.session,self.recorder,item[2]) if item else ()
        key=(str(target),size,lines)
        if key==self.watermark_key:
            return
        target.delete('watermark')
        self.watermark_key=key
        if not lines:
            return
        vw,vh=fit_video_size(item[1].size,size)
        # Anchor within the displayed image, not its letterbox.
        if vw<170 or vh<90:
            return
        right=(size[0]+vw)//2-8
        bottom=(size[1]+vh)//2-8
        font=('Consolas',max(8,min(15,vw//65)))
        label=target.create_text(right-6,bottom-5,anchor='se',text='\n'.join(lines),
                                 justify='right',font=font,fill='white',tags='watermark')
        x1,y1,x2,y2=target.bbox(label)
        bg=target.create_rectangle(x1-5,y1-4,x2+5,y2+4,fill='#101720',outline='',tags='watermark')
        target.tag_lower(bg,label)
    def check_listener(self):
        try: self.port=listening()
        finally: self.check_busy=False
    def tick(self):
        if self.closed: return
        now=time.monotonic(); raw=self.feed.snapshot(); status,detail,frame,decode,attempt,seq,logs=raw; ai,dev,result=self.detector.snapshot()
        if now-self.last_check>3 and not self.check_busy:
            self.last_check=now; self.check_busy=True; threading.Thread(target=self.check_listener,daemon=True).start()
        live=status=='Live' and frame is not None and now-frame.received<=1
        active=self.detector.thread is not None and self.detector.thread.is_alive(); reader=self.feed.thread is not None and self.feed.thread.is_alive()
        owned=self.server.proc is not None and self.server.proc.poll() is None
        self.server_status.config(text='Server: '+self.server.status(self.port),wraplength=208)
        self.start_server.config(state='disabled' if owned or self.port else 'normal'); self.stop_server.config(state='normal' if owned else 'disabled')
        self.connect_btn.config(state='disabled' if reader else 'normal'); self.disconnect_btn.config(state='normal' if reader else 'disabled')
        self.ai_start.config(state='disabled' if active else 'normal'); self.ai_stop.config(state='normal' if active else 'disabled')
        privacy_mode=self.model.get()==CUSTOM_MODEL
        for i,field in enumerate(self.fields):
            field.config(state='disabled' if active or (privacy_mode and i in (1,2,3,5,6)) or (i==0 and self.category.get()==WORLD_PROFILE) else 'readonly')
        self.plate_mode_box.configure(state='disabled' if privacy_mode else 'readonly')
        self.badge.config(text='LIVE' if live else status.upper(),fg=ACCENT if live else WARN)
        self.ai_status.config(text=ai,fg=WARN if ai.startswith('Error') else ACCENT); self.ai_device.config(text='Device: '+dev)
        if ai.startswith('Error') and self.last_ai_error!=ai: self.last_ai_error=ai; self.server.log('AI '+ai)
        valid=valid_result(raw,result,now)
        if self.session.active and (status!='Live' or self.session.attempt!=attempt):
            self.finish_archive(now,'Stream ended or reader restarted')
        old_id=self.session.session_id
        self.session.update(now,live,attempt,result if valid and ai=='Detecting' and not privacy_mode and not getattr(result,'redacted_preview',False) else None,
                            self.category.get(),stream_open=status=='Live')
        if self.session.active and self.session.session_id!=old_id:
            self.begin_archive()
        self.recorder.tick(self.session,now)
        self.update_record_controls(live)
        fstate,fsample,factive=self.context_worker.snapshot()
        tstate,tsample=self.target_worker.snapshot()
        target_mode=self.plate_mode.get()!='Off'
        tvalid=target_mode and ai=='Detecting' and target_current(tsample,raw,now)
        target_note=tstate if target_mode else 'Off'
        if tvalid: target_note+=f' | {tsample.ms:.0f} ms | '+('Target found' if tsample.found else 'No target')
        self.target_note.configure(text=target_note)
        fvalid=ai=='Detecting' and florence_visible(fsample,raw,now)
        self.florence_toggle.configure(text='Stop Florence-2' if factive else 'Start Florence-2',state='normal' if not privacy_mode and (factive or active) else 'disabled')
        fw,fh=self.context_worker.input_size
        note=f'{fstate}\nInput: {fw} x {fh}'
        if fvalid:
            note+=f'\n{len(fsample.boxes)} candidate masks | {fsample.ms:.0f} ms'
        if self.florence_note.cget('text')!=note:
            self.florence_note.configure(text=note)
        # Keep the exact-frame sample, but do not hold it beyond one second.
        sample_current=fvalid and 0<=now-fsample.primary.received<=1.0
        if not sample_current or self.view.get()!='Combined sample':
            self.combined_key=None; self.combined_image=None
        target_shown=not privacy_mode and tvalid and self.view.get()=='Combined sample'
        combined=not privacy_mode and not target_mode and use_combined_sample(self.view.get(),sample_current)
        if privacy_mode:
            item=(('redacted',result.attempt,result.sequence),result.image,result.received,None) if valid and ai=='Detecting' and getattr(result,'redacted_preview',False) else None
        elif target_shown:
            primary=tsample.primary
            item=(('target',primary.attempt,primary.sequence,primary.received),tsample.image,primary.received,primary)
        elif combined:
            primary=fsample.primary
            sample_key=(primary.attempt,primary.sequence,primary.received)
            if self.combined_key!=sample_key:
                self.combined_image=render_sample(fsample); self.combined_key=sample_key
            item=(('combined',*sample_key),self.combined_image,primary.received,primary)
        elif self.view.get() in ('AI overlay','Combined sample') and valid and not getattr(result,'redacted_preview',False): item=(('ai',result.attempt,result.sequence),result.image,result.received,result)
        elif live:
            key=('raw',attempt,frame.sequence)
            img=self.displayed[1] if self.displayed and self.displayed[0]==key else Image.frombytes('RGB',(WIDTH,HEIGHT),frame.data)
            item=(key,img,frame.received,None)
        else: item=None
        self.displayed=item
        target=self.full_canvas if self.full_canvas is not None else self.canvas
        size=(max(1,target.winfo_width()),max(1,target.winfo_height()))
        key=(str(target),item[0] if item else 'empty',size)
        if key!=self.render_key:
            target.delete('all'); self.photo=None; self.watermark_key=None
            if item:
                source=item[1]
                dimensions=fit_video_size(source.size,size)
                img=source if source.size==dimensions else source.resize(dimensions,Image.Resampling.BILINEAR)
                self.photo=ImageTk.PhotoImage(img); target.create_image(size[0]//2,size[1]//2,image=self.photo)
                if self.full_canvas is not None and combined:
                    target.create_text(12,12,anchor='nw',text='COMBINED SAMPLE',fill='#c084fc',font=('Segoe UI',12,'bold'))
            else: target.create_text(size[0]//2,size[1]//2,text='WAITING FOR REDACTION PREVIEW' if privacy_mode else 'NO FRESH VIDEO\nConnect DJI GO 4 to the local RTMP server',fill=MUTED,font=('Segoe UI',13),justify='center',width=max(100,size[0]-35))
            self.render_key=key
        self.draw_watermark(target,size,item)
        layout_width=max(1,self.canvas.winfo_width())
        shown_result=item[3] if item else None
        frame_line=frame_text(shown_result if target_shown or combined or (valid and shown_result is result) else None,
                              self.category.get(),live,self.view.get()!='Raw video')
        if target_shown or combined:
            frame_line='Sampled YOLO observations | '+frame_line
        session_line=session_text(self.session,now)
        for widget,text in ((self.frame_observations,frame_line),(self.session_observations,session_line)):
            wrap=max(180,layout_width-20)
            if widget.cget('text')!=text or int(widget.cget('wraplength'))!=wrap:
                widget.configure(text=text,wraplength=wrap)
        self.view_note.config(text='BEST-EFFORT REDACTION PREVIEW' if privacy_mode else 'LIVE TARGET TEST' if target_shown else 'COMBINED SAMPLE' if combined else 'AI FRAME' if shown_result else 'RAW VIDEO' if item else 'NO VIDEO',fg='#c084fc' if combined else ACCENT)
        self.detail.config(text=f'{detail}  |  Reader attempt {attempt}'+('  |  Redaction only; misses possible' if privacy_mode else '  |  AI pending — showing raw feed' if live and self.view.get()!='Raw video' and not valid and not combined else ''),wraplength=max(200,layout_width))
        values={'DECODE FPS':f'{decode:.1f}' if live else '—','AI FPS':f'{result.rate:.1f}' if valid else '—','AI WORK ms':f'{result.elapsed_ms:.1f}' if valid else '—','LOCAL AGE':f'{(now-item[2])*1000:.0f} ms' if item else '—','OBJECTS':str(len(shown_result.detections)) if shown_result else '—'}
        for k,v in values.items(): self.metrics[k].config(text=v)
        # Counts always correspond to displayed annotated frame, not a newer raw frame.
        table_key=(shown_result.attempt,shown_result.sequence) if shown_result else None
        if table_key!=self.last_table:
            self.table.delete(*self.table.get_children()); self.last_table=table_key
            if shown_result:
                c=counts(shown_result)
                for name,n in sorted(c.items()): self.table.insert('', 'end',values=(name,n,f'{max(d.confidence for d in shown_result.detections if d.label==name):.0%}'))
        if shown_result:
            timings=' | '.join(f'{name} {ms:.1f} ms' for name,ms in shown_result.model_times)
            extra=shown_result.secondary_state
            if timings or extra:
                self.ai_device.config(text='Device: '+dev+'\n'+timings+'\n'+extra[:180])
            people=sum(d.label=='person' for d in shown_result.detections); vehicles=sum(d.label in ROAD_CLASSES and d.label!='person' for d in shown_result.detections)
            self.summary.config(text=f'People {people}  |  Vehicles {vehicles}\n{len(shown_result.detections)} candidates')
        else: self.summary.config(text='Privacy preview only; no object counts' if privacy_mode else 'No annotated frame displayed')
        if now-self.last_log_time>.5:
            self.last_log_time=now; entries=tuple(sorted(self.server.get_logs()+logs,key=lambda x:x[0])[-30:])
            if entries!=self.last_logs:
                self.last_logs=entries; self.log_text.config(state='normal'); self.log_text.delete('1.0','end'); self.log_text.insert('end','\n'.join(f'{t}  {m}' for t,m in entries)); self.log_text.see('end'); self.log_text.config(state='disabled')
        self.root.after(30,self.tick)
    def close(self):
        self.finish_archive(time.monotonic(),'Console closed')
        self.closed=True; self.exit_fullscreen(); self.stop_target(); self.context_worker.stop(); self.detector.stop(); self.feed.stop(); self.root.withdraw()
        # Only owned server is stopped. Do not block Tk during process cleanup.
        def cleanup():
            self.feed.close(); self.server.stop()
        worker=threading.Thread(target=cleanup,daemon=True); worker.start()
        deadline=time.monotonic()+10
        def check():
            if not worker.is_alive() or time.monotonic()>deadline: self.root.destroy()
            else: self.root.after(80,check)
        check()

if __name__=='__main__':
    root=tk.Tk(); Console(root); root.mainloop()
