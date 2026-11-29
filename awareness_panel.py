"""Optional Tk environmental summary panel. No new inference or persistent state."""
import tkinter as tk
from situational_awareness import display_summary

BG='#101720'
PANEL='#1a2532'
FG='#e9eff6'
MUTED='#a0afbf'
ACCENT='#59d7b0'
WARN='#ffc582'


class AwarenessPanel:
    def __init__(self,root,on_close,on_review=None,on_export=None,on_record=None):
        self.window=tk.Toplevel(root)
        self.window.title('AstraSentinel | MK-III Environmental Observations')
        self.window.configure(bg=BG)
        self.window.geometry('650x800')
        self.window.minsize(480,640)
        self.window.protocol('WM_DELETE_WINDOW',on_close)
        self.last_key=None
        self.label(self.window,'ASTRASENTINEL / MK-III',18,ACCENT).pack(anchor='w',padx=14,pady=(12,4))
        self.status=self.label(self.window,'Waiting for AI output',10,MUTED)
        self.status.pack(fill='x',padx=14,pady=(0,8))
        self.cards=[]
        for name in ('Road vehicle candidates','Infrastructure candidates','Environmental hazard candidates'):
            card=tk.Frame(self.window,bg=PANEL)
            card.pack(fill='x',padx=14,pady=4)
            self.label(card,name,10,MUTED).pack(anchor='w',padx=10,pady=(5,0))
            number=self.label(card,'—',19,FG)
            number.pack(anchor='w',padx=10)
            detail=self.label(card,'Not evaluated',9,MUTED)
            detail.configure(wraplength=380)
            detail.pack(fill='x',padx=10,pady=(0,5))
            self.cards.append((number,detail))
        self.note=self.label(self.window,'Frame-level model candidates only; no incident determination.',10,WARN)
        self.note.configure(wraplength=450)
        self.note.pack(fill='x',padx=14,pady=8)
        session=tk.Frame(self.window,bg=PANEL)
        session.pack(fill='x',padx=14,pady=(0,8))
        self.session_text=self.label(session,'SESSION TOTALS | Waiting for fresh video',10,FG)
        self.session_text.configure(wraplength=550)
        self.session_text.pack(fill='x',padx=10,pady=8)
        buttons=tk.Frame(session,bg=PANEL); buttons.pack(fill='x',padx=10,pady=(0,8))
        tk.Button(buttons,text='Copy session summary',command=self.copy_session,bg='#344456',fg=FG,relief='flat').pack(side='left')
        if on_review is not None:
            tk.Button(buttons,text='Review frozen counts',command=on_review,bg='#344456',fg=FG,relief='flat').pack(side='left',padx=6)

        self.label(session,'Recording and folder export are in the main console.',9,MUTED).pack(fill='x',padx=10,pady=(0,6))
        self.record_btn=None
        if on_export is not None or on_record is not None:
            tools=tk.Frame(session,bg=PANEL); tools.pack(fill='x',padx=10,pady=(0,6))
            if on_export is not None:
                tk.Button(tools,text='Export session CSV',command=on_export,bg='#344456',fg=FG,relief='flat').pack(side='left')
            if on_record is not None:
                self.record_btn=tk.Button(tools,text='Record analytics',command=on_record,bg='#344456',fg=FG,relief='flat')
                self.record_btn.pack(side='left',padx=6)
        self.record_status=self.label(session,'Not recording',9,MUTED)
        self.record_status.configure(wraplength=570)
        self.record_status.pack(fill='x',padx=10,pady=(0,6))
        self.archive_status=self.label(session,'No session folder',9,MUTED)
        self.archive_status.configure(wraplength=570)
        self.archive_status.pack(fill='x',padx=10,pady=(0,6))

    def update_archive(self,text):
        if self.archive_status.cget('text')!=text:
            self.archive_status.configure(text=text)

    def update_recording(self,recorder):
        if self.record_btn is not None:
            self.record_btn.configure(text='Stop recording' if recorder.active else 'Record analytics',state='disabled' if recorder.worker and recorder.worker.is_alive() else 'normal')
        if self.record_status.cget('text')!=recorder.status:
            self.record_status.configure(text=recorder.status)

    @staticmethod
    def label(parent,text,size,color):
        return tk.Label(parent,text=text,bg=parent.cget('bg'),fg=color,
                        font=('Segoe UI',size),justify='left',anchor='w')

    def update(self,result,profile,live,frozen,overlay):
        key=(result.attempt,result.sequence,profile) if result is not None else None
        key=(key,live,frozen,overlay)
        if key==self.last_key:
            return
        self.last_key=key
        summary,status=display_summary(result,profile,live,frozen,overlay)
        self.status.configure(text=status+('  |  '+', '.join(summary.engines) if summary else ''))
        for i,(number,detail) in enumerate(self.cards):
            group=summary.groups[i] if summary else None
            number.configure(text=str(group.count) if group and group.count is not None else '—')
            labels=', '.join(f'{n} {label}' for label,n in group.labels) if group else ''
            detail.configure(text=(group.coverage if group else 'Not evaluated')+(' | '+labels if labels else ''))
        self.note.configure(text=(summary.hazard_note if summary else status)+'\nCounts are candidate boxes, not unique objects.')

    def update_session(self,text):
        if self.session_text.cget('text')!=text:
            self.session_text.configure(text=text)

    def copy_session(self):
        self.window.clipboard_clear()
        self.window.clipboard_append(self.session_text.cget('text'))

    def close(self):
        self.window.destroy()
