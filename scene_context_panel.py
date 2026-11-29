"""Optional scene context window. No data is stored or exported."""
import time
import tkinter as tk
from scene_context import visible


class ContextPanel:
    def __init__(self, root, worker, on_close):
        self.worker = worker
        self.window = tk.Toplevel(root)
        self.window.title('AstraSentinel | Experimental Scene Context')
        self.window.geometry('480x340')
        self.window.configure(bg='#101720')
        self.window.protocol('WM_DELETE_WINDOW', on_close)
        def label(text, color='#e9eff6', size=11):
            widget = tk.Label(self.window,text=text,bg='#101720',fg=color,
                              font=('Segoe UI',size),justify='left',anchor='w',wraplength=440)
            widget.pack(fill='x',padx=16,pady=7)
            return widget
        label('FLORENCE-2 / SCENE CONTEXT','#59d7b0',16)
        label('Opt-in coarse environmental suggestions only. Not verified facts or a safety assessment.')
        bar = tk.Frame(self.window,bg='#101720'); bar.pack(fill='x',padx=16,pady=5)
        self.start = tk.Button(bar,text='Start context',command=worker.start)
        self.start.pack(side='left')
        self.stop = tk.Button(bar,text='Stop context',command=worker.stop)
        self.stop.pack(side='left',padx=8)
        self.state = label('Stopped','#ffc582')
        self.result = label('No fresh suggestions','#59d7b0',14)
        self.metrics = label('—')
        label('64 × 36 input; no raw captions, OCR, identifiers, history or export. Coarse input is not a guarantee of anonymity.','#a0afbf',9)

    def update(self, raw, now):
        state,result,active = self.worker.snapshot()
        self.start.configure(state='disabled' if active else 'normal')
        self.stop.configure(state='normal' if active else 'disabled')
        self.state.configure(text=state)
        if visible(result,raw,now):
            self.result.configure(text=', '.join(result.categories) or 'No supported suggestion')
            self.metrics.configure(text=f'Local age {now-result.received:.1f}s | Work {result.ms:.0f} ms')
        else:
            self.result.configure(text='No fresh suggestions')
            self.metrics.configure(text='—')

    def close(self):
        self.worker.stop()
        self.window.destroy()
