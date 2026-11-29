"""Pure preview layout and view-selection helpers."""


def fit_video_size(source, available):
    sw,sh=source
    aw,ah=available
    if min(sw,sh,aw,ah)<=0:
        raise ValueError('Dimensions must be positive.')
    scale=min(aw/sw,ah/sh)
    return max(1,min(aw,round(sw*scale))),max(1,min(ah,round(sh*scale)))


def use_combined_sample(view, fresh):
    # A completed background inference never forces the live preview to hold.
    return view=='Combined sample' and bool(fresh)


def split_recording_note(note):
    status,sep,path=note.partition('\n')
    if sep and path.startswith(('Storage: ','Folder: ')):
        return status,path.split(': ',1)[1]
    return note,''
