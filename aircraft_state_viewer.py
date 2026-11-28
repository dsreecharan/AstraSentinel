"""Local historical aircraft instruments. No live video, positions or geographic map."""
import argparse
import csv
import math
import time
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from aircraft_replay import CHANNELS, load_replay, display_value, chart_segments

BG='#101720'
PANEL='#1a2532'
FG='#e9eff6'
MUTED='#a0afbf'
ACCENT='#59d7b0'
WARN='#ffc582'


class Viewer:
    def __init__(self,root,path=None):
        self.root=root
        root.title('AstraSentinel | MK-IV-C Historical Aircraft State')
        root.geometry('1120x760')
        root.minsize(850,600)
        root.configure(bg=BG)
        self.replay=None
        self.playing=False
        self.position=0.
        self.anchor=0.
        self.seeking=False
        self.speed=tk.StringVar(value='1')
        self.channel=tk.StringVar(value='OSD.height')
        self.time=tk.DoubleVar(value=0)
        self.status=tk.StringVar(value='Open a decoded DJI CSV')
        top=tk.Frame(root,bg=BG); top.pack(fill='x',padx=14,pady=10)
        tk.Label(top,text='ASTRASENTINEL / HISTORICAL AIRCRAFT STATE',bg=BG,fg=ACCENT,font=('Segoe UI',15,'bold')).pack(side='left')
        ttk.Button(top,text='Open CSV',command=self.open).pack(side='right')
        tk.Label(root,textvariable=self.status,bg=BG,fg=MUTED,anchor='w').pack(fill='x',padx=14)
        body=tk.Frame(root,bg=BG); body.pack(fill='both',expand=True,padx=14,pady=8)
        left=tk.Frame(body,bg=PANEL); left.pack(side='left',fill='y',padx=(0,12))
        self.labels={}
        for key,(name,unit) in CHANNELS.items():
            label=tk.Label(left,text=name+': N/A',bg=PANEL,fg=FG,anchor='w',font=('Segoe UI',10))
            label.pack(fill='x',padx=10,pady=3)
            self.labels[key]=label
        right=tk.Frame(body,bg=BG); right.pack(side='left',fill='both',expand=True)
        self.attitude=tk.Canvas(right,bg=PANEL,height=210,highlightthickness=0)
        self.attitude.pack(fill='x')
        select=ttk.Combobox(right,textvariable=self.channel,values=list(CHANNELS),state='readonly')
        select.pack(fill='x',pady=8); select.bind('<<ComboboxSelected>>',lambda _:self.draw_chart())
        self.chart=tk.Canvas(right,bg=PANEL,highlightthickness=0)
        self.chart.pack(fill='both',expand=True)
        self.chart.bind('<Configure>',lambda _:self.draw_chart())
        self.attitude.bind('<Configure>',lambda _:self.render_attitude())
        controls=tk.Frame(root,bg=BG); controls.pack(fill='x',padx=14,pady=6)
        self.toggle=ttk.Button(controls,text='Play',command=self.toggle_play)
        self.toggle.pack(side='left')
        ttk.Button(controls,text='Restart',command=lambda:self.seek(0)).pack(side='left',padx=5)
        speed=ttk.Combobox(controls,textvariable=self.speed,values=('0.5','1','2','4'),width=5,state='readonly')
        speed.pack(side='left',padx=5); speed.bind('<<ComboboxSelected>>',lambda _:self.reset_anchor())
        tk.Label(controls,text='Playback speed',bg=BG,fg=MUTED).pack(side='left')
        self.clock=tk.Label(controls,text='0.00 / 0.00 s',bg=BG,fg=FG)
        self.clock.pack(side='right')
        self.scale=ttk.Scale(root,from_=0,to=1,variable=self.time,command=self.on_seek)
        self.scale.pack(fill='x',padx=14,pady=6)
        tk.Label(root,text='Historical decoder values only. Height datum and orientation conventions unverified. No GPS path or video synchronization.',bg=BG,fg=WARN,wraplength=850).pack(fill='x',padx=14,pady=(0,8))
        if path:
            self.load(path)
        root.after(50,self.tick)

    def open(self):
        path=filedialog.askopenfilename(filetypes=[('Decoded DJI CSV','*.csv')])
        if path: self.load(path)

    def load(self,path):
        try:
            replay=load_replay(path)
        except (OSError,ValueError,csv.Error) as exc:
            messagebox.showerror('Replay',str(exc)); return
        self.playing=False
        self.toggle.configure(text='Play')
        self.replay=replay
        self.scale.configure(to=max(.001,replay.duration))
        rate=f'{1/replay.interval:.2f} Hz' if replay.interval else 'N/A'
        self.status.set(f'{len(replay.times)} samples | median cadence {rate} | historical only')
        self.seek(0)
        self.draw_chart()

    def reset_anchor(self):
        self.anchor=time.monotonic()

    def seek(self,seconds):
        if not self.replay: return
        self.position=max(0,min(float(seconds),self.replay.duration))
        self.reset_anchor()
        self.render()

    def on_seek(self,value):
        if not self.seeking: self.seek(float(value))

    def toggle_play(self):
        if not self.replay: return
        if self.position>=self.replay.duration: self.seek(0)
        self.playing=not self.playing
        self.toggle.configure(text='Pause' if self.playing else 'Play')
        self.reset_anchor()

    def tick(self):
        if self.playing and self.replay:
            now=time.monotonic()
            self.position=min(self.replay.duration,self.position+(now-self.anchor)*float(self.speed.get()))
            self.anchor=now
            if self.position>=self.replay.duration:
                self.playing=False
                self.toggle.configure(text='Play')
            self.render()
        self.root.after(50,self.tick)

    def render(self):
        if not self.replay: return
        sample=self.replay.sample(self.position)
        for key,label in self.labels.items():
            value=display_value(self.replay,key,sample)
            label.configure(text=CHANNELS[key][0]+': '+value,fg=WARN if 'unverified' in value or 'verify zero' in value or value=='N/A' else FG)
        self.clock.configure(text=f'{self.position:.2f} / {self.replay.duration:.2f} s')
        self.seeking=True
        self.time.set(self.position)
        self.seeking=False
        self.render_attitude()
        self.cursor()

    def render_attitude(self):
        c=self.attitude; c.delete('all')
        w,h=max(1,c.winfo_width()),max(1,c.winfo_height())
        if not self.replay: return
        s=self.replay.sample(self.position) or {}
        for cx,key,title in [(w*.25,'OSD.yaw','Aircraft yaw'),(w*.75,'GIMBAL.pitch','Gimbal pitch')]:
            cy=h*.47; r=min(63,h*.31,w*.16)
            c.create_oval(cx-r,cy-r,cx+r,cy+r,outline=MUTED)
            c.create_line(cx-r,cy,cx+r,cy,fill='#344456')
            c.create_line(cx,cy-r,cx,cy+r,fill='#344456')
            val=s.get(key)
            if val is not None:
                angle=math.radians(val)
                dx,dy=(math.sin(angle),-math.cos(angle)) if key=='OSD.yaw' else (math.cos(angle),-math.sin(angle))
                c.create_line(cx,cy,cx+r*.85*dx,cy+r*.85*dy,fill=ACCENT,width=3,arrow='last')
            c.create_text(cx,h-25,text=title+': '+(f'{val:.1f} deg' if val is not None else 'N/A'),fill=FG)
        c.create_text(w/2,12,text='Recorded angles — not a calibrated 3D pose',fill=MUTED)

    def draw_chart(self):
        c=self.chart; c.delete('all')
        self.bounds=None
        if not self.replay: return
        w,h=max(1,c.winfo_width()),max(1,c.winfo_height())
        if w<80 or h<70: return
        key=self.channel.get()
        vals=[v for v in self.replay.columns[key] if v is not None]
        if not vals:
            c.create_text(w/2,h/2,text='No valid samples',fill=WARN); return
        lo,hi=min(vals),max(vals)
        if hi==lo: lo-=1; hi+=1
        x0,x1,y0,y1=48,w-15,23,h-26
        self.bounds=(x0,x1,y0,y1)
        def xy(t,v): return x0+(x1-x0)*t/max(.001,self.replay.duration),y1-(y1-y0)*(v-lo)/(hi-lo)
        c.create_rectangle(x0,y0,x1,y1,outline='#344456')
        c.create_text(x0-4,y0,text=f'{hi:.1f}',anchor='e',fill=MUTED)
        c.create_text(x0-4,y1,text=f'{lo:.1f}',anchor='e',fill=MUTED)
        c.create_text(w/2,10,text=CHANNELS[key][0]+' (decoder values)',fill=FG)
        c.create_text(x0,h-12,text='0 s',fill=MUTED)
        c.create_text(x1,h-12,text=f'{self.replay.duration:.1f} s',anchor='e',fill=MUTED)
        for seg in chart_segments(self.replay,key):
            pts=[v for t,n in seg for v in xy(t,n)]
            if len(pts)>=4: c.create_line(*pts,fill=ACCENT,width=1.5)
            elif pts: c.create_oval(pts[0]-1,pts[1]-1,pts[0]+1,pts[1]+1,fill=ACCENT,outline='')
        self.cursor()

    def cursor(self):
        self.chart.delete('cursor')
        if not self.replay or not getattr(self,'bounds',None): return
        x0,x1,y0,y1=self.bounds
        x=x0+(x1-x0)*self.position/max(.001,self.replay.duration)
        self.chart.create_line(x,y0,x,y1,fill=WARN,tags='cursor')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('csv',nargs='?')
    args=parser.parse_args()
    root=tk.Tk()
    Viewer(root,args.csv)
    root.mainloop()
