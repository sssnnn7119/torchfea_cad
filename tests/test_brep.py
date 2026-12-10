import gmsh
import pytest

from torchfea_cad import (CADHistory, convert_faces_to_nurbs, entity_signature,
                         match_entity_names, occ_session, read_brep_topology,
                         remove_unused_brep_entities)


@pytest.mark.parametrize('check_volume', [False, pytest.param(True, marks=pytest.mark.xfail(
    strict=True, reason='Inherited NURBS sewing changes the signed volume of a through-hole solid with Gmsh 4.15.2.'))])
def test_trimmed_nurbs_and_persistent_boundary_names(check_volume):
    history = CADHistory()
    block = history.add_box(dx=4, dy=4, dz=2)
    tool = history.add_cylinder(x=2, y=2, radius=.5, dz=2)
    history.cut(block.id, tool.id)
    with occ_session('nurbs-and-holes') as builder:
        volumes = builder.replay(history.operations)
        faces = [tag for dim, tag in gmsh.model.getBoundary([(3, tag) for tag in volumes], oriented=False)]
        before = read_brep_topology(faces)
        assert any(len(face.loops) == 2 for face in before.faces.values())
        gmsh.model.occ.remove([(3, tag) for tag in volumes], recursive=False)
        converted = convert_faces_to_nurbs(faces)
        shell = gmsh.model.occ.addSurfaceLoop(converted, sewing=True)
        solid = gmsh.model.occ.addVolume([shell])
        gmsh.model.occ.synchronize()
        remove_unused_brep_entities(solid)
        boundary = [tag for dim, tag in gmsh.model.getBoundary([(3, solid)], oriented=False)]
        converted_topology = read_brep_topology(boundary)
        assert all(face.is_nurbs for face in converted_topology.faces.values())
        assert any(len(face.loops) == 2 for face in converted_topology.faces.values())
        tags = list(converted_topology.vertex_tags.values())
        names = match_entity_names(0, tags, {name: vertex.coordinates for name, vertex in converted_topology.vertices.items()}, 'vertex')
        assert set(names.values()) == set(converted_topology.vertices)
        restored = read_brep_topology(boundary,
            edge_map={name: edge.signature for name, edge in converted_topology.edges.items()},
            vertex_map={name: vertex.coordinates for name, vertex in converted_topology.vertices.items()},
            face_loops={name: face.loops for name, face in converted_topology.faces.items()})
        assert set(restored.faces) == set(converted_topology.faces)
        if check_volume:
            assert gmsh.model.occ.getMass(3, solid) == pytest.approx(32 - .5 * 3.141592653589793, rel=1e-4)
    assert not gmsh.isInitialized()
