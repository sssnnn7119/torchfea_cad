# torchfea_cad

独立的 Python 历史建模 CAD 模块，迁自 TorchFEA 的 Python 版本。特征历史通过
Gmsh 的 OCC 接口重建几何，OCP（OpenCASCADE Python 绑定）负责原生显示三角化和
闭合面拆分，Gmsh 负责有限元体网格剖分。

基础包只依赖 NumPy、Gmsh 和 cadquery-ocp；不导入 TorchFEA、PyTorch 或 TorchFEA 的 UI。

## 安装

需要 Python 3.12 或更新版本，以及对应平台的依赖 wheel。

```sh
python -m pip install -e .
```

Linux 如果缺少 `libGLU.so.1`，先安装系统运行库，例如 Ubuntu/Debian：

```sh
sudo apt-get install libglu1-mesa
```

## 建模、预览、剖分和保存

```python
from torchfea_cad import CADModel, export_step

model = CADModel(mesh_size=1.0)
history = model.add_part("plate")
block = history.add_box(dx=10, dy=8, dz=3)
tool = history.add_cylinder(x=5, y=4, radius=1, dz=3)
history.cut(block.id, tool.id)
history.add_surface_set("skin", "all")

preview = history.preview()                 # 显示三角形，不生成 FE 体网格
mesh = model.mesh_part_data("plate")        # 独立的 NumPy 网格数据
print(mesh.nodes.shape, mesh.connectivity.shape)
print(mesh.set_nodes.keys(), mesh.surfaces.keys())

export_step(history, "plate.step")          # 不依赖体网格
model.save("plate.json")                    # 保存特征、选择和内嵌 STEP 数据
restored = CADModel.load("plate.json")
```

`MeshData.nodes` 为 `[N, 3]` 坐标，`connectivity` 为 `[E, 4]` 的 C3D4 连接表，
网格索引从零开始。`set_nodes`、`set_elements` 和 `surfaces` 保存已解析的集合。

## 对接 TorchFEA（可选）

在同一 Python 环境安装 TorchFEA 后，可以显式转换：

```python
part = mesh.to_torchfea()
```

原版的调用接口仍保留：

```python
part = history.mesh(1.0)
part = model.mesh_part("plate", 1.0)
# 或：from torchfea_cad import create_part
```

这些接口返回 TorchFEA 的 `Part`，需要安装对应的 TorchFEA 和 PyTorch。
与当前 C++ 项目联合开发时，可先安装相邻目录的 TorchFEA，再安装可选依赖：

```sh
python -m pip install -e ../torchfea
python -m pip install -e ".[torchfea]"
```

转换层支持原 Python 前端与当前 ctypes 前端。较早的 ctypes 前端没有外表面名称
设置接口时，转换会同时保留内核要求的 `extern` 别名和用户自定义的外表面名称。
独立的 `MeshData` 始终保留 CAD 定义中的集合命名。

## 模块与接口

- `operations.py`：六种基本体、STEP 导入、布尔操作、平移/旋转/缩放/镜像，以及特征复制和 ID 重映射。
- `history.py`：`CADHistory`、`CADModel`、`CADSetDefinition`。
- `builder.py`：按顺序重放特征并管理输入消费和实体生命周期。
- `occ.py`：预览、STEP 导出、`generate_mesh()`、`create_part()` 和受管理的 `occ_session()`。
- `native.py`、`tessellation.py`、`meshing.py`：精确 BREP 传递、OCC 三角化和周期面拆分后的实体映射恢复。
- `brep.py`：面/边/顶点拓扑、几何签名、名称恢复、NURBS 转换和多余实体清理。
- `mesh.py`：独立网格数据与可选的 TorchFEA 转换。

旧导入路径 `from torchfea.cad import ...` 改为 `from torchfea_cad import ...`。
原来的 `.mesh()` / `.mesh_part()` / `create_part()` 继续用于 TorchFEA 集成；
独立使用时采用 `.mesh_data()` / `.mesh_part_data()` / `generate_mesh()`。

选择器沿用 `cad:all`、`cad:surface:<tag>`、`cad:curve:<tag>`、
`cad:vertex:<tag>` 和 `cad:volume:<tag>`。生成的基础集合及自动 CAD 集合命名沿用原版。

## 验证与已知限制

```sh
python -m pip install -e ".[test]"
python -m pytest
python -m build
```

CI 覆盖 Linux、Windows 和 macOS。测试包括基本体、布尔与变换、显示预览、网格拓扑、
集合选择、STEP 的 Unicode 路径及往返、历史保存和不依赖 TorchFEA 的包导入。

本次迁移保留原版 NURBS 转换算法。原版转换后的面重新缝合成带孔实体时，在
Gmsh 4.15.2 环境下存在有向体积异常；对应回归测试标记为严格 `xfail`，修复后会提示
更新该标记。NURBS 实体重组暂不作为已验证的生产路径。名称恢复仅适用于未改变拓扑、
且几何签名能唯一匹配的情况。

来源与迁移范围见 [ORIGIN.md](ORIGIN.md)。
