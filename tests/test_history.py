import pytest

from torchfea_cad import Box, CADHistory, CADModel, Cut, Cylinder, Rotate, StepImport


def test_feature_parameters_copy_and_history_order():
    box = Box(' plate ', dx='10')
    tool = Cylinder('tool', x=5, radius=1)
    cut = Cut('cut', box.id, tool.id)
    history = CADHistory([box, tool, cut])
    assert box.id == 'plate' and box.dx == 10.
    assert box.kind == 'box'
    assert box.parameter_names == ('x', 'y', 'z', 'dx', 'dy', 'dz')
    assert cut.parameter_names == ()
    assert cut.input_ids == ('plate', 'tool')
    assert history.final_feature_ids() == ['cut']
    copied = cut.copy_with_mapped_ids('B_cut', {'plate': 'B_plate', 'tool': 'B_tool'})
    assert copied.input_ids == ('B_plate', 'B_tool')
    assert cut.input_ids == ('plate', 'tool')
    with pytest.raises(KeyError):
        cut.copy_with_mapped_ids('bad', {})
    with pytest.raises(ValueError):
        history.add(Box('plate'))


def test_selections_are_definitions_until_meshing():
    history = CADHistory()
    history.add_surface_set('wall', 7)
    history.add_node_set('point', 3)
    history.add_element_set('solid', 2)
    assert [selection.selector for selection in history.sets] == ['cad:surface:7', 'cad:vertex:3', 'cad:volume:2']
    history.add_surface_set('wall', 'all')
    assert len(history.sets) == 3
    assert history.sets[-1].selector == 'cad:all'
    history.remove_surface_set('wall')
    assert [selection.name for selection in history.sets] == ['point', 'solid']


def test_history_save_load_keeps_types_and_order(tmp_path):
    model = CADModel(mesh_size=1.5)
    history = model.add_part('z')
    model.add_part('a')
    box = history.add_box(dx=3)
    history.translate(box.id, dx=5)
    history.add_surface_set('skin', 'all')
    path = tmp_path / '历史.json'
    model.save(path)
    restored = CADModel.load(path)
    assert list(restored) == ['z', 'a']
    assert restored.mesh_size == 1.5
    saved = restored.get_part('z')
    assert type(saved.operations[0]) is Box
    assert saved.final_feature_ids() == ['Translate-1']
    assert saved.operations[1].input_ids == ('Box-1',)
    assert saved.sets[0].selector == 'cad:all'
    with pytest.raises(TypeError):
        CADHistory.load(path)
