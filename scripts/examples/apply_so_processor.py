# SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: MIT
# Apply a Scene Optimizer processor to a USD stage file.

import omni.usd
from omni.scene.optimizer.core import ExecutionContext
from pxr import UsdUtils, Sdf
import json
from omni.scene.optimizer.core.scripts import commands
import carb


def _get_context(stage, analysis=False, report=False, verbose=True):
    """Get an execution context"""
    context = ExecutionContext()
    context.usdStageId = UsdUtils.StageCache().Get().Insert(stage).ToLongInt()

    if verbose:
        context.verbose = 1

    if analysis:
        context.analysisMode = 1

    if report:
        context.generateReport = 1

    return context


def remove_coinciding_meshes():
    stage = omni.usd.get_context().get_stage()
    OPERATION = "findCoincidingMeshes"

    context = _get_context(stage, report=True)
    args = {
    "meshPrimPaths": [],
    "tolerance": 0.001,
}
    #args["tolerance"] = 0.5
    args = json.dumps(args)
    success, opResult = omni.kit.commands.execute(
                    "SceneOptimizerOperation", operation=OPERATION, context=context, args=args
                )
    if success:
        sets = opResult[2]
        if sets is None:
            print("No coincident geometry sets with one or more overlapping meshes has been identified")
            return

        print(f'{len(sets)} coincident geometry sets with one or more overlapping meshes has been identified')
        for set in sets:
            keep = set[0]
            print(f'Keeping {keep}')
            delete = set[1:]
            for prim_path in delete:
                print(f'Removing {prim_path}')
                stage.RemovePrim(Sdf.Path(prim_path))


def list_scene_optimizer_list_operation_arguments(operation):
    """ List all available arguments for given operation """
    cmd = commands.SceneOptimizerListOperationArguments(operation)
    op_arguments = cmd.do()
    for op_arg in op_arguments:
        print(op_arg)
        carb.log_info(op_arg)


def list_scene_optimizer_operations():
    """ List all available operations """
    cmd = commands.SceneOptimizerListOperations()
    operations = cmd.do()
    carb.log_info('List of scene optimizer operations - this is the string to pass to operation argument')
    for operation in operations:
        print(operation)
        carb.log_info(operation)

if __name__ == "__main__":
    pass
    # remove_coinciding_meshes()

    # To find all the available processors
    # list_scene_optimizer_operations()

    # To find all the available arguments for a given operation
    # list_scene_optimizer_list_operation_arguments("findCoincidingMeshes")