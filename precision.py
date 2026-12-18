"""Clip-specific analysis and export settings."""
from PySide6.QtWidgets import *
from review import choices,spin,button,line
import anatomy

def settings(studio):
    if not studio.jobs:return studio.message('Add a clip to the queue first.')
    studio.pause()
    job=studio.jobs[studio.choice.currentIndex()]
    n=job['hi']-job['lo']+1
    opt=job.get('anatomy',{})
    d=QDialog(studio)
    d.setWindowTitle('Anatomy | '+job['name'])
    box=QVBoxLayout(d)
    scope=choices(anatomy.SCOPES)
    scope.setCurrentText(opt.get('scope','Off'))
    style=choices(anatomy.STYLES)
    style.setCurrentText(opt.get('style','Classic'))
    start=spin(1,n,opt.get('start',1))
    end=spin(1,n,opt.get('end',n))
    edge=spin(0,16,opt.get('edge',6))
    smooth=spin(0,3,opt.get('smooth',1))
    detail=spin(1,100,opt.get('detail',6))
    def preset():
        scope.setCurrentText('Every frame')
        style.setCurrentText('Anatomical')
        edge.setValue(7);smooth.setValue(0);detail.setValue(2)
    box.addWidget(button('Martial arts precision',preset))
    line(box,'Refine',scope,'From',start,'To',end)
    line(box,'Edge search (px)',edge,'Smoothing',smooth,'Keep areas from (px)',detail)
    line(box,'AI video and PNG style',style)
    note=QLabel('Ranges use preview frame numbers starting at 1. Flagged frames still need a pose scan. Classic uses the baseline mask. Other styles use refined masks where available. Coloured regions and internal lines are estimates. Original exports are unchanged.')
    note.setWordWrap(True);note.setMinimumWidth(480)
    box.addWidget(note)
    def save(test):
        options=dict(scope=scope.currentText(),style=style.currentText(),start=start.value(),
                     end=end.value(),edge=edge.value(),smooth=smooth.value(),detail=detail.value())
        if start.value()>end.value():return studio.message('Check the frame range.')
        if scope.currentIndex()==0 and style.currentIndex()!=0:return studio.message('Choose a refinement scope or use Classic.')
        job.update(anatomy=options,status='Ready')
        studio.reset_review();studio.modified()
        d.accept()
        if test:studio.analyse(12)
    line(box,button('Cancel',d.reject),button('Save settings',lambda:save(False)),button('Save and test 12 frames',lambda:save(True)))
    d.exec()
