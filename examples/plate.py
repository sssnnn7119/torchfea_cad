"""Build a plate with a hole and generate a standalone mesh."""
from pathlib import Path
import argparse

from torchfea_cad import CADModel, export_step


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=Path('output'))
    arguments = parser.parse_args()
    arguments.output.mkdir(parents=True, exist_ok=True)
    model = CADModel(mesh_size=1.0)
    history = model.add_part('plate')
    block = history.add_box(dx=10, dy=8, dz=3)
    tool = history.add_cylinder(x=5, y=4, radius=1, dz=3)
    history.cut(block.id, tool.id)
    history.add_surface_set('skin', 'all')
    mesh = model.mesh_part_data('plate')
    export_step(history, str(arguments.output / 'plate.step'))
    model.save(arguments.output / 'plate.json')
    print(f'{len(mesh.nodes)} nodes, {len(mesh.connectivity)} C3D4 elements')
    print(f'Output: {arguments.output.resolve()}')


if __name__ == '__main__':
    main()
