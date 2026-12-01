"""Per-character display materials; never modify the imported asset."""
import copy
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QLabel,QComboBox,QPushButton,
    QCheckBox,QDialogButtonBox,QColorDialog,QMessageBox,QFormLayout,QDoubleSpinBox)
from .preview_material import settings


def edit(window, character):
    source=str(window.character_path(character['asset']).resolve())
    textures=next((data['asset'].get('textures') for data in window.character_assets.values()
                   if data['asset'].get('textures',{}).get('key')==source),None)
    if not textures or not textures['batches']:
        QMessageBox.information(window,'Materials & Textures','Show the character and wait for its materials to load, then try again.')
        return
    original=copy.deepcopy(character.get('preview_materials',{}))
    changes=copy.deepcopy(original)
    dialog=QDialog(window);dialog.setWindowTitle('Materials & Textures — '+character['name']);dialog.setMinimumWidth(440)
    layout=QVBoxLayout(dialog)
    layout.addWidget(QLabel('Applies to this character in preview and playblast.'))
    selector=QComboBox();selector.setObjectName('materialSelector');layout.addWidget(selector)
    for i,batch in enumerate(textures['batches']):
        selector.addItem(batch.get('material_name') or f'Material {i+1}',str(i))
    enabled=QCheckBox('Enable texture');enabled.setObjectName('textureEnabled');layout.addWidget(enabled)
    image=QComboBox();image.setObjectName('textureImage');image.addItem('Original texture',None)
    for name,pixels in textures['images'].items():
        image.addItem(f'{name} · {pixels.shape[1]} × {pixels.shape[0]}',name)
    layout.addWidget(image)
    info=QLabel();layout.addWidget(info)
    form=QFormLayout();layout.addLayout(form)
    uv=[]
    for label,minimum,maximum in [('Tile U',.01,100.),('Tile V',.01,100.),('Offset U',-100.,100.),('Offset V',-100.,100.)]:
        box=QDoubleSpinBox();box.setRange(minimum,maximum);box.setDecimals(3);box.setSingleStep(.1)
        box.setObjectName(label.replace(' ','').lower());form.addRow(label,box);uv.append(box)
    choose=QPushButton('Choose Color...');layout.addWidget(choose)
    tint=QCheckBox('Tint texture with chosen color');layout.addWidget(tint)
    color_reset=QPushButton('Use original color');layout.addWidget(color_reset)
    reset=QPushButton('Restore selected material');layout.addWidget(reset)
    reset_all=QPushButton('Restore all original materials');layout.addWidget(reset_all)
    buttons=QDialogButtonBox(QDialogButtonBox.Save|QDialogButtonBox.Cancel);layout.addWidget(buttons)
    buttons.accepted.connect(dialog.accept);buttons.rejected.connect(dialog.reject)
    def redraw():
        character['preview_materials']=copy.deepcopy(changes)
        window.motion_view.update()
        multi=getattr(window,'multi_viewport',None)
        if multi:multi.refresh()
    def refresh():
        key=selector.currentData();override=changes.get(key,{})
        batch=textures['batches'][selector.currentIndex()];value=settings(batch,override)
        color=QColor.fromRgbF(*value['rgba'][:3])
        choose.setStyleSheet('background-color:'+color.name()+'; color:'+('black' if color.lightnessF()>.5 else 'white'))
        controls=[enabled,image,tint,*uv]
        for control in controls:control.blockSignals(True)
        enabled.setChecked(override.get('texture_enabled',True))
        image.setCurrentIndex(max(0,image.findData(override.get('texture_image'))))
        tint.setChecked(value['tint'])
        for box,number in zip(uv,(*value['scale'],*value['offset'])):box.setValue(number)
        for control in controls:control.blockSignals(False)
        selected=override.get('texture_image',batch['image'])
        info.setText('No image for this material; using material color.' if selected not in textures['images'] else f'Texture: {selected}')
        tint.setEnabled(value['colored']);color_reset.setEnabled(value['colored'])
        reset.setEnabled(bool(override));image.setEnabled(enabled.isChecked())
        for box in uv:box.setEnabled(enabled.isChecked())
    def texture_changed(*_):
        key=selector.currentData();value=changes.setdefault(key,{})
        value['texture_enabled']=enabled.isChecked()
        if image.currentData() is None:value.pop('texture_image',None)
        else:value['texture_image']=image.currentData()
        value['uv_scale']=[box.value() for box in uv[:2]]
        value['uv_offset']=[box.value() for box in uv[2:]]
        redraw();refresh()
    def pick():
        key=selector.currentData();batch=textures['batches'][selector.currentIndex()]
        rgb=settings(batch,changes.get(key))['rgba'][:3]
        color=QColorDialog.getColor(QColor.fromRgbF(*rgb),dialog,'Material Color')
        if color.isValid():
            value=changes.setdefault(key,{})
            value.update(color=[color.redF(),color.greenF(),color.blueF()],tint=tint.isChecked())
            redraw();refresh()
    def set_tint(checked):
        changes.setdefault(selector.currentData(),{})['tint']=checked;redraw()
    def restore_color():
        value=changes.get(selector.currentData(),{})
        value.pop('color',None);value.pop('tint',None);redraw();refresh()
    def restore():
        changes.pop(selector.currentData(),None);redraw();refresh()
    def restore_all():
        changes.clear();redraw();refresh()
    selector.currentIndexChanged.connect(refresh);choose.clicked.connect(pick);tint.toggled.connect(set_tint)
    enabled.toggled.connect(texture_changed);image.currentIndexChanged.connect(texture_changed)
    for box in uv:box.valueChanged.connect(texture_changed)
    color_reset.clicked.connect(restore_color);reset.clicked.connect(restore);reset_all.clicked.connect(restore_all);refresh()
    if dialog.exec()==QDialog.Accepted:
        try:window.save_characters()
        except Exception as error:
            character['preview_materials']=original
            QMessageBox.warning(window,'Materials & Textures',str(error))
    else:character['preview_materials']=original
    window.motion_view.update()
    multi=getattr(window,'multi_viewport',None)
    if multi:multi.refresh()
