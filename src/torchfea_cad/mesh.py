"""Standalone mesh data and the optional TorchFEA conversion boundary."""
from __future__ import annotations

from dataclasses import dataclass, field
import importlib

import numpy as np


C3D4_FACES = {0: [0, 2, 1], 1: [0, 1, 3], 2: [1, 2, 3], 3: [0, 3, 2]}


def as_numpy(value):
    """Read a NumPy array or an optional caller-owned Torch Tensor on the CPU."""
    if hasattr(value, 'detach'):
        value = value.detach().cpu().numpy()
    return np.asarray(value)


class SurfaceSets(dict):
    """Named element/side groups, without finite-element solver state."""
    @property
    def _surface_dict(self):
        return self


@dataclass
class MeshElement:
    """C3D4 connectivity retained in the original CAD conversion layout."""
    _elems: np.ndarray

    @property
    def surfaceid_map(self):
        return C3D4_FACES

    @property
    def _elems_index(self):
        return np.arange(len(self._elems), dtype=np.int64)

    def extract_boundary_surface_set(self):
        from .occ import _tet_face_lookup
        lookup = _tet_face_lookup(self._elems, self.surfaceid_map)
        groups = {side: [] for side in self.surfaceid_map}
        for match in lookup.values():
            if match is not None:
                row, side = match
                groups[side].append(row)
        return [(np.sort(np.asarray(rows, dtype=np.int64)), side)
                for side, rows in groups.items() if rows]


@dataclass
class MeshData:
    """A standalone CPU mesh with resolved CAD selections and no TorchFEA dependency.

    ``nodes`` has shape [N, 3], ``connectivity`` has shape [E, 4], and all mesh
    indices are zero-based. CAD entity tags remain in the runtime maps.
    """
    nodes: np.ndarray
    connectivity: np.ndarray
    exterior_surface: str = 'extern'
    set_nodes: dict[str, np.ndarray] = field(default_factory=dict)
    set_elements: dict[str, np.ndarray] = field(default_factory=dict)
    surfaces: SurfaceSets = field(default_factory=SurfaceSets)
    elems: dict[str, MeshElement] = field(init=False)

    def __post_init__(self):
        self.nodes = np.asarray(self.nodes, dtype=float).reshape(-1, 3)
        self.connectivity = np.asarray(self.connectivity, dtype=np.int64).reshape(-1, 4)
        self.elems = {'C3D4': MeshElement(self.connectivity)}

    def add_node_set(self, name, indices):
        self.set_nodes[str(name)] = as_numpy(indices).astype(np.int64, copy=False).ravel()
        return str(name)

    def add_element_set(self, name, indices):
        self.set_elements[str(name)] = as_numpy(indices).astype(np.int64, copy=False).ravel()
        return str(name)

    def add_surface_set(self, name, groups):
        self.surfaces[str(name)] = [(as_numpy(rows).astype(np.int64, copy=False).ravel(), int(side))
                                    for rows, side in groups]
        return str(name)

    def to_torchfea(self):
        """Construct a TorchFEA Part using the installed Python or ctypes frontend.

        Geometry and meshing remain independent of TorchFEA. This method imports
        Torch/TorchFEA only when explicitly requested by the caller.
        """
        try:
            fe = importlib.import_module('torchfea')
        except ModuleNotFoundError as error:
            if error.name != 'torchfea':
                raise
            raise ImportError('Install TorchFEA to convert this mesh. Standalone CAD users can use MeshData directly.') from error
        import torch

        native = hasattr(fe, 'C3D4') and hasattr(fe, 'Part')
        device = torch.get_default_device()
        nodes = torch.tensor(self.nodes, dtype=torch.get_default_dtype(), device=device)
        connectivity = torch.tensor(self.connectivity, dtype=torch.long, device=device)
        labels = torch.arange(len(connectivity), dtype=torch.long, device=device)
        if native:
            part = fe.Part(nodes)
            element = fe.C3D4(labels, connectivity)
        else:
            from torchfea.model.part import Part
            from torchfea.model.elements import initialize_element
            part = Part(nodes)
            element = initialize_element('C3D4', labels, connectivity)
        part.add_element(element, 'C3D4')
        if not native:
            part.exterior_surface = self.exterior_surface
        elif hasattr(part, 'set_exterior_surface'):
            part.set_exterior_surface(self.exterior_surface)
        for name, indices in self.set_nodes.items():
            part.add_node_set(name, torch.tensor(indices, dtype=torch.long, device='cpu') if native else indices)
        for name, indices in self.set_elements.items():
            part.add_element_set(name, torch.tensor(indices, dtype=torch.long, device='cpu') if native else indices)
        for name, groups in self.surfaces.items():
            values = [(torch.tensor(rows, dtype=torch.long, device='cpu'), side) for rows, side in groups] if native else groups
            part.add_surface_set(name, values)
        if native and self.exterior_surface != 'extern' and not hasattr(part, 'set_exterior_surface'):
            # Older ctypes frontends keep the kernel's exterior name fixed.
            # Retain its required alias as well as the caller's named selection.
            part.add_surface_set('extern', [(torch.tensor(rows, dtype=torch.long, device='cpu'), side)
                                           for rows, side in self.surfaces[self.exterior_surface]])
        if native:
            part._cad_mesh_data = self
        else:
            for name in ('_gmsh_surface_sets', '_gmsh_surface_nodes', '_gmsh_volume_elements',
                         '_gmsh_vertex_nodes', '_gmsh_curve_nodes'):
                if hasattr(self, name):
                    setattr(part, name, getattr(self, name))
        return part
