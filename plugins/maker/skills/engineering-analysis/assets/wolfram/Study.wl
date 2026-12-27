(* Compare declared inputs locally. No initialization cells, downloads or writes. *)
BeginPackage["MakerStudy`"];
StudyRows::usage = "StudyRows[data] computes the reference rows for a study.";
StudyCheck::usage = "StudyCheck[data, table] compares the Wolfram values with imported CSV rows.";
StudyPanel::usage = "StudyPanel[data] explores one input at a time.";
StudyView::usage = "StudyView[data, index, fraction] returns a single static panel.";
Begin["`Private`"];

value[m_, p_] := Switch[m,
  "head01" | "head11",
    BesselJZero[If[m == "head01", 0, 1], 1] Sqrt[p["tension_N_m"]/p["density_kg_m2"]] /
      (Pi (p["diameter_mm"]/1000)),
  "ring_mass", 1000 p["density_kg_m3"] (Pi p["mean_mm"]/1000) (Pi (p["rod_mm"]/2000)^2),
  "rod_EI", p["modulus_GPa"] 10^9 Pi (p["rod_mm"]/1000)^4/64,
  "bar_EI", p["modulus_GPa"] 10^9 (p["width_mm"]/1000) (p["depth_mm"]/1000)^3/12,
  "string_tension", p["linear_g_m"]/1000 (2 (p["scale_mm"]/1000) p["pitch_Hz"])^2,
  "open_tube", p["sound_m_s"]/(2 p["effective_mm"]/1000),
  _, $Failed
];

output[m_] := Switch[m, "head01", "mode01_Hz", "head11", "mode11_Hz",
  "ring_mass", "mass_g", "rod_EI" | "bar_EI", "EI_Nm2",
  "string_tension", "tension_N", "open_tube", "frequency_Hz"];

evaluate[c_, x_] := N[value[c["model"], Join[c["parameters"], <|c["vary"] -> x|>]]];

caseRows[c_] := If[c["model"] == "series",
  ({c["id"], "series", c["input"], First[#], c["output"], Last[#]} & /@ c["points"]),
  ({c["id"], c["model"], c["vary"], #, output[c["model"]], evaluate[c, #]} & /@
    {c["low"], c["parameters"][c["vary"]], c["high"]})];

StudyRows[data_] := Flatten[caseRows /@ data["cases"], 1];

near[a_, b_] := TrueQ[NumberQ[a] && NumberQ[b] && Abs[a - b] <= 10^-9 Max[1, Abs[b]]];
match[a_, b_] := Length[b] == 6 && a[[{1, 2, 3, 5}]] === b[[{1, 2, 3, 5}]] &&
  near[a[[4]], b[[4]]] && near[a[[6]], b[[6]]];

StudyCheck[data_, table_] := Module[{actual = StudyRows[data], mismatches},
  If[!ListQ[table] || Length[table] != Length[actual] + 1 ||
     First[table] =!= {"case", "model", "input", "x", "output", "y"},
     Return["Check the reference header and row count."]];
  mismatches = Flatten[Position[MapThread[match, {actual, Rest[table]}], False]];
  If[mismatches === {}, "Reference rows agree. This checks arithmetic only.",
    Row[{"Check data rows ", mismatches}]]
];

StudyView[data_, index_, fraction_] := Module[
  {c = data["cases"][[index]], rows, i, point, x, plot, axes, summary},
  rows = caseRows[c];
  axes = rows[[1, {3, 5}]];
  If[c["model"] == "series",
    i = 1 + Round[fraction (Length[rows] - 1)];
    point = rows[[i, {4, 6}]];
    summary = "Imported observations. No fitted curve or solver execution.";
    plot = ListPlot[rows[[All, {4, 6}]], PlotStyle -> Darker[Green], PlotRange -> All],
    x = c["low"] + fraction (c["high"] - c["low"]);
    point = {x, evaluate[c, x]};
    summary = Row[{"Nominal inputs   ", c["parameters"]}];
    plot = Plot[evaluate[c, t], {t, c["low"], c["high"]},
      PlotStyle -> Darker[Green], PlotRange -> All]
  ];
  Column[{Style[c["id"], 16, Bold], c["basis"], summary,
    Show[plot, Frame -> True, Axes -> False, FrameLabel -> axes, ImageSize -> 450,
      Epilog -> {Darker[Orange], PointSize[.022], Point[point]}],
    Grid[{axes, N[point]}, Frame -> All], data["limits"]}, Spacings -> 1]
];

StudyPanel[data_] := With[{choices = MapIndexed[First[#2] -> #1["id"] &, data["cases"]]},
  Manipulate[StudyView[data, idx, fraction],
    {{idx, 1, "Case"}, choices, ControlType -> PopupMenu},
    {{fraction, .5, "Position in range"}, 0, 1, .01, Appearance -> "Labeled"},
    ControlPlacement -> Top]
];

End[];
EndPackage[];
