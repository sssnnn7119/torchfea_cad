import importlib
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

import numpy as np
import pytest

from torchfea_cad import MeshData, preview_discrete_part


def test_package_import_does_not_import_torch_or_torchfea():
    package = Path(__file__).resolve().parents[1] / 'src'
    script = f"import sys; sys.path.insert(0, {str(package)!r}); import torchfea_cad; assert 'torch' not in sys.modules; assert 'torchfea' not in sys.modules"
    subprocess.run([sys.executable, '-I', '-c', script], check=True)


def test_torchfea_conversion_is_explicit_and_reports_missing_backend(monkeypatch):
    from torchfea_cad import mesh as module
    def missing(name):
        raise ModuleNotFoundError("No module named 'torchfea'", name='torchfea')
    monkeypatch.setattr(module.importlib, 'import_module', missing)
    data = MeshData(np.zeros((4, 3)), [[0, 1, 2, 3]])
    with pytest.raises(ImportError, match='Install TorchFEA'):
        data.to_torchfea()


def test_conversion_uses_the_public_ctypes_frontend(monkeypatch):
    class Part:
        def __init__(self, nodes):
            self.nodes, self.elements, self.node_sets, self.element_sets, self.surfaces = nodes, {}, {}, {}, {}
        def add_element(self, element, name): self.elements[name] = element
        def add_node_set(self, name, indices): self.node_sets[name] = indices
        def add_element_set(self, name, indices): self.element_sets[name] = indices
        def add_surface_set(self, name, faces): self.surfaces[name] = faces
    class C3D4:
        def __init__(self, labels, connectivity): self.labels, self.connectivity = labels, connectivity
    fake_torch = SimpleNamespace(get_default_device=lambda: 'cpu', get_default_dtype=lambda: np.float64,
                                 long=np.int64, tensor=lambda value, dtype, device: np.asarray(value, dtype=dtype),
                                 arange=lambda size, dtype, device: np.arange(size, dtype=dtype))
    monkeypatch.setitem(sys.modules, 'torch', fake_torch)
    monkeypatch.setitem(sys.modules, 'torchfea', SimpleNamespace(Part=Part, C3D4=C3D4))
    data = MeshData(np.zeros((4, 3)), [[0, 1, 2, 3]], exterior_surface='outer')
    data.add_node_set('all', range(4))
    data.add_element_set('all', [0])
    data.add_surface_set('outer', [([0], 0)])
    part = data.to_torchfea()
    np.testing.assert_array_equal(part.elements['C3D4'].connectivity, data.connectivity)
    assert set(part.surfaces) == {'outer', 'extern'}
    assert part._cad_mesh_data is data
    part.nodes = np.ones((4, 3))
    np.testing.assert_array_equal(preview_discrete_part(part)[0]["points"], part.nodes)
