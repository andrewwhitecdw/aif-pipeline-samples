# SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: MIT
"""
Normals Valid Checker - AIF Custom Rule
=======================================

Custom AIF validator rule that checks mesh normals for finite values (NaN/Inf)
and correct interpolation counts. Does not flag near-zero or non-unit normals,
which occur on small faces and do not cause visual artifacts.

The subdivision scheme check from the built-in NormalsValidChecker is omitted
because AIFGeomShallBeMeshChecker already requires non-subdivided meshes.
"""

import math

from pxr import Usd, UsdGeom

from omni.asset_validator import BaseRuleChecker, register_rule


def _get_normals_source(mesh, time=None):
    """Get the effective normals from either primvars:normals or the normals attribute."""
    if time is None:
        time = Usd.TimeCode.EarliestTime()

    pvars = UsdGeom.PrimvarsAPI(mesh.GetPrim())
    pv = pvars.GetPrimvar("normals")
    if pv and pv.HasValue():
        interp = pv.GetInterpolation()
        values = pv.Get(time) or []
        if pv.IsIndexed():
            idx = pv.GetIndices(time) or []
            topo_count = len(idx)
        else:
            idx = []
            topo_count = len(values)
        return (interp, values, topo_count)

    attr = mesh.GetNormalsAttr()
    if attr and attr.HasValue():
        values = attr.Get(time) or []
        interp = mesh.GetNormalsInterpolation()
        return (interp, values, len(values))

    return None


@register_rule("AIF")
class AIFNormalsValidChecker(BaseRuleChecker):
    """Validates mesh normals for finite values and interpolation count correctness.

    Does not flag near-zero or non-unit normals, which occur on small geometry
    and do not cause visual artifacts.
    """

    @staticmethod
    def _is_finite_vec3(v):
        return all(math.isfinite(c) for c in v)

    def CheckPrim(self, prim: Usd.Prim) -> None:
        if not prim.IsA(UsdGeom.Mesh):
            return

        mesh = UsdGeom.Mesh(prim)
        src = _get_normals_source(mesh)
        if src is None:
            return

        interp, normals, topo_count = src

        valid_interps = {
            UsdGeom.Tokens.vertex,
            UsdGeom.Tokens.varying,
            UsdGeom.Tokens.uniform,
            UsdGeom.Tokens.faceVarying,
            UsdGeom.Tokens.constant,
        }
        if interp not in valid_interps:
            self._AddFailedCheck(
                message=f"Mesh '{prim.GetPath()}' has invalid normals interpolation: '{interp}'.",
                at=prim,
            )
            return

        face_counts = mesh.GetFaceVertexCountsAttr().Get() or []
        indices = mesh.GetFaceVertexIndicesAttr().Get() or []
        points = mesh.GetPointsAttr().Get() or []

        if interp in (UsdGeom.Tokens.vertex, UsdGeom.Tokens.varying):
            expected = len(points)
        elif interp == UsdGeom.Tokens.uniform:
            expected = len(face_counts)
        elif interp == UsdGeom.Tokens.faceVarying:
            expected = len(indices)
        else:
            expected = 1

        if topo_count != expected:
            self._AddFailedCheck(
                message=(
                    f"Mesh '{prim.GetPath()}' normals have {topo_count} elements "
                    f"but expected {expected} for '{interp}' interpolation."
                ),
                at=prim,
            )

        nonfinite_count = 0
        for n in normals:
            if not self._is_finite_vec3(n):
                nonfinite_count += 1

        if nonfinite_count:
            self._AddError(
                message=(
                    f"Mesh '{prim.GetPath()}' has {nonfinite_count} normal(s) with "
                    f"non-finite components (NaN/Inf)."
                ),
                at=prim,
            )
