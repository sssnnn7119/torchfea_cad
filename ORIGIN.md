# Source provenance

The CAD modules were extracted from `sssnnn7119/torchfea`, local reference
`origin/v1`, CAD tree `7e671fb13c9b6371f6ac10f2c87b92fe67f7d049`.
This tree is identical to the CAD directory in baseline commit
`243499660ec8548c0cbec2ae74115e40b2d2f6b1`.

The package namespace changes from `torchfea.cad` to `torchfea_cad`.
Feature definitions, ordered history replay, BREP preview, STEP import/export,
periodic-face preparation and mesh topology mapping originate in those modules.
TorchFEA integration is optional and isolated from the CAD dependency graph.

Migration changes:

- Internal imports use the independent package namespace and CAD-local serializer.
- Original geometry, history replay, tessellation, periodic-face splitting and
  topology-selection algorithms are retained.
- Standalone `MeshData` separates CAD meshing from optional TorchFEA conversion.
  The original Part-returning APIs remain available through that conversion.
- History definitions can be saved and loaded as versioned UTF-8 JSON.
- The sphere preview treats roundoff-sized pole curves as degenerate rather
  than requiring an exactly zero floating-point length.
- The original NURBS sewing volume defect is tracked by a strict xfail test;
  migration does not claim to repair that upstream algorithm.
