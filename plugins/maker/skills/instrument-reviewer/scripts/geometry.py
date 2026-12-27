"""STEP occurrence inspection. All coordinates are world millimetres."""
from OCP.Bnd import Bnd_Box
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common, BRepAlgoAPI_Section
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps
from OCP.IFSelect import IFSelect_RetDone
from OCP.STEPCAFControl import STEPCAFControl_Reader
from OCP.TCollection import TCollection_ExtendedString
from OCP.TDataStd import TDataStd_Name
from OCP.TDF import TDF_Label
from OCP.TDocStd import TDocStd_Document
from OCP.TopAbs import TopAbs_SOLID
from OCP.TopExp import TopExp_Explorer
from OCP.TopLoc import TopLoc_Location
from OCP.XCAFDoc import XCAFDoc_DocumentTool
from OCP.collections import Sequence_TDF_Label
from OCP.gp import gp_Dir, gp_Pln, gp_Pnt


def explore(shape, kind):
    it = TopExp_Explorer(shape, kind)
    while it.More():
        yield it.Current()
        it.Next()


def name(label):
    attr = TDataStd_Name()
    return attr.Get().ToExtString() if label.FindAttribute(TDataStd_Name.GetID_s(), attr) else ""


def occurrences(path):
    """Preserve separate instances, including repeated references and nested placements."""
    doc = TDocStd_Document(TCollection_ExtendedString("BinXCAF"))
    tool = XCAFDoc_DocumentTool.ShapeTool_s(doc.Main())
    reader = STEPCAFControl_Reader()
    if reader.ReadFile(str(path)) != IFSelect_RetDone or not reader.Transfer(doc):
        raise ValueError("STEP import failed")
    roots = Sequence_TDF_Label()
    tool.GetFreeShapes(roots)

    def walk(labels, loc, prefix, names):
        for i in range(1, labels.Length() + 1):
            label = labels.Value(i)
            ref = TDF_Label()
            linked = tool.GetReferredShape_s(label, ref)
            if not linked:
                ref = label
            key = f"{prefix}.{i}" if prefix else str(i)
            title = name(label) or name(ref) or key
            children = Sequence_TDF_Label()
            tool.GetComponents_s(ref, children)
            if children.Length():
                yield from walk(children, loc * tool.GetLocation_s(label), key, names + [title])
            else:
                # GetShape on the component already includes its own local transform.
                shape = tool.GetShape_s(label)
                if shape.IsNull():
                    raise ValueError(f"Null STEP leaf {key}")
                yield key, names + [title], name(ref), shape.Moved(loc)

    yield from walk(roots, TopLoc_Location(), "", [])


def bounds(shape):
    box = Bnd_Box()
    BRepBndLib.AddOptimal_s(shape, box, False, False)
    if box.IsVoid():
        return None
    return [*box.CornerMin().Coord(), *box.CornerMax().Coord()]


def volume(shape):
    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(shape, props, True)
    return abs(props.Mass())


def inventory(path):
    rows, shapes = [], {}
    for key, trail, product, shape in occurrences(path):
        shapes[key] = shape
        valid = BRepCheck_Analyzer(shape).IsValid()
        solids = list(explore(shape, TopAbs_SOLID))
        rows.append(dict(id=key, path=trail, product=product, valid=valid,
                         solids=len(solids), bounds_mm=bounds(shape),
                         sum_solid_volume_mm3=sum(map(volume, solids)) if valid and solids else None))
    if not rows:
        raise ValueError("No STEP occurrences transferred")
    return rows, shapes


def pair(a, b):
    """Return both distance and intersection. Coincident faces need interpretation."""
    distance = BRepExtrema_DistShapeShape(a, b)
    if not distance.IsDone():
        raise ValueError("Distance calculation failed")
    result = {"gap_mm": distance.Value(), "common_mm3": None}
    if all(next(explore(s, TopAbs_SOLID), None) is not None for s in (a, b)):
        op = BRepAlgoAPI_Common(a, b)
        if not op.IsDone() or op.Shape().IsNull():
            raise ValueError("Boolean intersection failed")
        result["common_mm3"] = volume(op.Shape())
    return result


def section(shape, axis, offset_mm):
    direction = tuple(float(axis == letter) for letter in "xyz")
    plane = gp_Pln(gp_Pnt(*(offset_mm * v for v in direction)), gp_Dir(*direction))
    op = BRepAlgoAPI_Section(shape, plane)
    if not op.IsDone():
        raise ValueError("Section failed")
    return op.Shape()
