# Severity annotation (E10 / E11)

30 leaf images, about 45 to 60 minutes. Images are in `data/annotation/images/` (chosen by `ml/severity_set.py select`).

## Start

```bash
cd ~/personal-projects/CropCare && labelme data/annotation/images --labels data/annotation/labels.txt --output data/annotation/labels
```

Keys: `Ctrl+N` new polygon, click points, click the first point to close. `D` next image, `A` previous. Autosave writes one JSON per image to `data/annotation/labels/`.

## What to draw on each image

1. **`leaf`**: one polygon around the whole main leaf (leaflets of the same leaf may each get their own `leaf` polygon). Follow the edge roughly, 15 to 30 points is enough. Include dead or dried parts of the leaf. Exclude background, stem, shadows and other leaves.
2. **`lesion`**: one polygon per diseased area *inside the leaf*. Count as lesion: brown/black spots, rust pustules, grey/tan dead tissue, yellow halos directly around spots, dried or blighted margins. Do not count: normal veins, light reflections, healthy pale areas, shadows.
3. **Many tiny spots** (maize rust, septoria): outline tight clusters, not single dots. Leave clear healthy gaps out when they are larger than about a spot's width. Aim for about 2 minutes per image; precision within a few % is fine.
4. **No visible lesion**: draw only the `leaf` polygon.

Parts of a lesion polygon outside the leaf are ignored. Overlapping lesion polygons are counted once.

## Rules

- Do not look at the app's or model's severity for these images before or while drawing.
- If an image is unusable (no single leaf, cannot see lesions), skip it and note the file name.

## When done

```bash
cd ml && PYTORCH_ENABLE_MPS_FALLBACK=1 ../.venv/bin/python severity_set.py evaluate
```

Writes `data/reports/severity_eval.json` (E10 mean absolute error, E11 band within ±1).
