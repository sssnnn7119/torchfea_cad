import sys

import gmsh
import numpy as np
import pytest

from torchfea_cad import CADHistory, CADModel, generate_mesh, occ_session, preview_discrete_part


@pytest.mark.parametrize('shape', ['box', 'wedge', 'cylinder', 'sphere', 'cone', 'torus'])
def test_primitives_preview_and_mesh_without_torchfea(shape):
    history = CADHistory()
    parameters = {'box': dict(dx=3, dy=2, dz=2), 'wedge': dict(dx=3, dy=2, dz=2, ltx=1),
                  'cylinder': dict(radius=1, dz=3), 'sphere': dict(radius=1),
                  'cone': dict(radius1=1, radius2=.3, dz=3),
                  'torus': dict(major_radius=3, minor_radius=1)}
    getattr(history, f'add_{shape}')(**parameters[shape])
    preview = history.preview()
    assert preview and not gmsh.isInitialized()
    assert all(record['triangles'].ndim == 2 and record['triangles'].shape[1] == 3 for record in preview)
    history.add_surface_set('skin', 'all')
    history.add_node_set('boundary', 'cad:surface:' + str(preview[0]['surface_tag']))
    history.add_element_set('body', 'cad:volume:' + str(preview[0]['volume_tags'][0]))
    mesh = history.mesh_data(1.)
    assert len(mesh.nodes) and len(mesh.connectivity)
    assert mesh.connectivity.min() >= 0 and mesh.connectivity.max() < len(mesh.nodes)
    assert len(mesh.set_nodes['boundary']) and len(mesh.set_elements['body'])
    assert len(mesh.set_nodes['surface_skin_nodes'])
    assert preview_discrete_part(mesh)[0]['discrete'] is True
    assert not gmsh.isInitialized()


def test_default_mesh_size_exterior_rename_and_cleanup():
    model = CADModel(mesh_size=1.)
    history = model.add_part('solid', CADHistory(exterior_surface='outer'))
    history.add_box(dx=2, dy=2, dz=2)
    mesh = model.mesh_part_data('solid')
    assert mesh.exterior_surface == 'outer'
    assert 'outer' in mesh.surfaces and 'extern' not in mesh.surfaces
    assert any(name.startswith('gmsh_surface_') for name in mesh.surfaces)
    for size in (0, -1, float('nan'), float('inf')):
        with pytest.raises(ValueError):
            generate_mesh(history, size)
        assert not gmsh.isInitialized()


def test_invalid_history_is_rejected_and_context_is_released():
    from torchfea_cad import Box, Cut, Translate
    for operations in ([Cut('future', 'a', 'b')], [Box('a'), Translate('b', 'a'), Translate('c', 'a')]):
        with pytest.raises(RuntimeError, match="CAD preview failed"):
            CADHistory(operations).preview()
        assert not gmsh.isInitialized()
