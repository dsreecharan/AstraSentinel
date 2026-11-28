"""Interactive synthetic calibration viewer; no external or live data."""
import tkinter as tk
from spatial_lab import Camera,footprint,polygon_area


def main():
    root=tk.Tk()
    root.title('AstraSentinel | MK-IV Synthetic Spatial Lab')
    root.geometry('980x650')
    root.configure(bg='#101720')
    root.minsize(750,520)
    controls=tk.Frame(root,bg='#1a2532')
    controls.pack(side='left',fill='y',padx=12,pady=12)
    view=tk.Frame(root,bg='#101720')
    view.pack(side='left',fill='both',expand=True,padx=(0,12),pady=12)
    tk.Label(controls,text='SYNTHETIC CALIBRATION',bg='#1a2532',fg='#59d7b0',font=('Segoe UI',12,'bold')).pack(padx=10,pady=12)
    canvas=tk.Canvas(view,bg='#101720',highlightthickness=0)
    canvas.pack(fill='both',expand=True)
    note=tk.Label(view,bg='#101720',fg='#e9eff6',justify='left',anchor='w',font=('Segoe UI',10))
    note.pack(fill='x')
    specs=(('Height (m)',5,100,30),('Heading (deg)',0,360,0),
           ('Depression (deg)',0,90,90),('Horizontal FOV (deg)',30,110,70))
    values=[]
    def draw(*_):
        if len(values)!=4:
            return
        cam=Camera(*(v.get() for v in values))
        pts=footprint(cam)
        w,h=max(1,canvas.winfo_width()),max(1,canvas.winfo_height())
        canvas.delete('all')
        cx,cy=w/2,h/2
        extent=max(25,max((abs(q) for p in pts for q in p),default=25)*1.2) if pts else 25
        scale=min(w,h)*.43/extent
        def pos(e,n): return cx+e*scale,cy-n*scale
        for i in range(-4,5):
            x,y=pos(i*extent/4,i*extent/4)
            canvas.create_line(x,0,x,h,fill='#253343')
            canvas.create_line(0,y,w,y,fill='#253343')
        canvas.create_text(cx,14,text='N',fill='#a0afbf')
        canvas.create_text(w-14,cy,text='E',fill='#a0afbf')
        if pts:
            coords=[v for p in pts for v in pos(*p)]
            canvas.create_polygon(*coords,fill='#264c4c',outline='#59d7b0',width=3)
        canvas.create_oval(cx-6,cy-6,cx+6,cy+6,fill='#65baff',outline='')
        canvas.create_text(cx+10,cy+12,text='Simulated aircraft',fill='#e9eff6',anchor='nw')
        area=polygon_area(pts)
        note.configure(text=f'Fictional flat plane | Vertical FOV {cam.vfov:.1f} deg | '+
                      (f'Footprint {area:.1f} square metres' if area is not None else 'Unavailable: corner ray reaches horizon')+
                      '\nZero roll, ideal pinhole optics. Not actual DJI calibration or a live geospatial map.')
    for name,lo,hi,initial in specs:
        var=tk.DoubleVar(value=initial)
        values.append(var)
        tk.Label(controls,text=name,bg='#1a2532',fg='#e9eff6').pack(anchor='w',padx=10)
        tk.Scale(controls,from_=lo,to=hi,resolution=1,variable=var,orient='horizontal',length=210,
                 bg='#1a2532',fg='#e9eff6',highlightthickness=0,command=draw).pack(padx=10,pady=(0,12))
    canvas.bind('<Configure>',draw)
    root.after_idle(draw)
    root.mainloop()


if __name__=='__main__':
    main()
