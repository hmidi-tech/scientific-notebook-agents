"""Verify distinct raster, image and contour calculations."""

import argparse
import math
from pathlib import Path

from scripts.build_distinct_mechanics_tasks import validate_models
from scripts.build_zenodo_task_handoff import ROOT


def points(coords):
    return [{"row":i,"col":j} for i,j in coords]


RECIPES = {
    "otsu_between_class_segmentation": (
        20280,3,"hv.Image",{"image":[[0,0,2],[0,3,3]]},
        "Use Otsu's threshold: a pixel is in the low class if its value is at most the threshold. "
        "Consider distinct observed values leaving both classes nonempty. Maximize the weighted "
        "between-class variance with the smallest threshold on ties. Return threshold and "
        "between_class_variance.",
        [{"threshold":0,"between_class_variance":16/9}],
    ),
    "local_adaptive_contrast_standardization": (
        20317,3,"hv.Image",{"image":[[1,2,3],[4,5,6],[7,8,9]],"locations":[[0,0],[1,1],[2,2]]},
        "At selected zero-based [row,column] locations use the centered 3-by-3 neighborhood, "
        "cropped at boundaries. Standardize its center value using local mean and population "
        "standard deviation. Use zero if standard deviation is zero. Return row, col and local_z.",
        [{"row":i,"col":i,"local_z":v} for i,v in enumerate([-math.sqrt(8/5),0.,math.sqrt(8/5)])],
    ),
    "summed_area_rectangle_queries": (
        20363,7,"img",{"image":[[1,3,2],[4,-1,7],[5,0,2]],"rectangles":[[0,1,2,3],[1,0,3,2],[0,0,0,3]]},
        "Build a summed-area table and use it to compute sums over zero-based "
        "[row_start, col_start, row_stop, col_stop] pixel rectangles with exclusive stop "
        "indices. Return query (zero-based input index) and sum, including zero for empty regions.",
        [{"query":i,"sum":v} for i,v in enumerate([11,8,0])],
    ),
    "gray_level_cooccurrence_texture": (
        20331,3,"hv.Raster",{"image":[[0,0,2],[2,0,2],[2,2,2]]},
        "Build the directed gray-level co-occurrence distribution for horizontally adjacent "
        "pixels with right neighbor, omitting wraparound. Use contrast as the probability-weighted "
        "square of intensity difference, angular_second_moment as summed squared joint probabilities, "
        "and homogeneity as expected 1/(1+absolute intensity difference). Return these three keys.",
        [{"contrast":2.,"angular_second_moment":5/18,"homogeneity":2/3}],
    ),
    "global_structural_similarity_index": (
        20377,3,"hv.Raster",{"first":[[0,2],[0,2]],"second":[[1,3],[1,3]],"constants":[1,1]},
        "Compute whole-image structural similarity using two given additive stabilizers "
        "[C1,C2]. Use population moments. Multiply (2*mean1*mean2+C1)/(mean1 squared+mean2 "
        "squared+C1) by (2*covariance+C2)/(variance1+variance2+C2). Return global_ssim.",
        [{"global_ssim":5/6}],
    ),
    "raster_foreground_principal_axis": (
        20378,3,"rectangle",{"points":[[-2,0],[2,0],[0,-1],[0,1]]},
        "Treat foreground pixel coordinates [x,y] as points with equal weight. Return "
        "orientation_deg of the leading central second-moment axis in [0,180) "
        "counterclockwise from +x and anisotropy (eigenvalue difference divided by sum).",
        [{"orientation_deg":0.,"anisotropy":.6}],
    ),
    "digital_euler_characteristic_holes": (
        20332,3,"rectangle",{"mask":[[1,1,1,0,0],[1,0,1,0,1],[1,1,1,0,1],[0,0,0,0,0]]},
        "For the binary raster, count foreground components using 4-neighbor connectivity. "
        "Use the same connectivity for the background and free exterior padding. A hole is a "
        "background component disconnected from the exterior. Return components, holes, "
        "and euler_number (components minus holes).",
        [{"components":2,"holes":1,"euler_number":1}],
    ),
    "cross_structuring_element_opening": (
        20317,3,"hv.Image",{"mask":[[0,1,0,0,1],[1,1,1,0,0],[0,1,0,0,0],[0,0,0,1,1]]},
        "Perform binary opening with a five-cell cross (center and its four edge neighbors). "
        "Use zero outside the raster. Return surviving row and col coordinates in lexicographic order.",
        points([(0,1),(1,0),(1,1),(1,2),(2,1)]),
    ),
    "manhattan_foreground_distance_transform": (
        20363,3,"hv.Image",{"mask":[[1,1,1],[1,1,1],[1,1,1]]},
        "For each foreground location compute minimum Manhattan distance to any background "
        "pixel, including the exterior padding as background. Return zero-based row, col "
        "and distance for all foreground cells in row-major order.",
        [{"row":i,"col":j,"distance":1+(i==j==1)} for i in range(3) for j in range(3)],
    ),
    "linearly_interpolated_isoline_crossings": (
        20303,5,"contours",{"profile":[0,4,3,-1,1],"level":.5},
        "Fit a piecewise linear curve through profile samples at successive integer coordinates. "
        "Find all crossings of the level, interpreting equality as above. Return left (index "
        "of the starting sample), crossing coordinate, and direction as rising or falling.",
        [{"left":0,"crossing":.125,"direction":"rising"},{"left":2,"crossing":2.625,"direction":"falling"},
         {"left":3,"crossing":3.75,"direction":"rising"}],
    ),
    "bilinear_patch_critical_saddle": (
        20309,10,"meshgrid",{"corners":[2,6,4,0]},
        "Interpret the given corner values as f(0,0), f(1,0), f(0,1), f(1,1) "
        "of a bilinear response surface on the unit square. Find the interior stationary point "
        "where both first partial derivatives vanish. Return its x, y and value.",
        [{"x":.25,"y":.5,"value":3.}],
    ),
    "marching_squares_checkerboard_pairing": (
        20350,5,"contours",{"corners":[6,0,1,5],"threshold":2},
        "Resolve the ambiguous marching-squares cell. Coordinates run from NW (0,0) "
        "to SE (1,1). Given corners NW,NE,SW,SE at checkerboard high/low classification, "
        "linearly locate each edge intersection. Use the mean of the four values as the center "
        "test. If center is at or above threshold, connect above-threshold corners through "
        "the cell interior, otherwise connect below-threshold corners. Return each contour "
        "segment as edge_1, edge_2 (lowercase edge names, alphabetically ordered), "
        "x1,y1,x2,y2; sort segments by edge names.",
        [{"edge_1":"east","edge_2":"north","x1":1.,"y1":.4,"x2":2/3,"y2":0.},
         {"edge_1":"south","edge_2":"west","x1":.25,"y1":1.,"x2":0.,"y2":.8}],
    ),
    "bilateral_edge_preserving_filter": (
        20289,3,"hv.Raster",
        {"image":[[2,0],[2,0]],"locations":[[0,0]],
         "spatial_variance":.5/math.log(2),"range_variance":2/math.log(2)},
        "Use a bilateral filter over the cropped 3-by-3 neighborhood. The weight equals "
        "exp(-spatial squared distance/(2*spatial_variance)-squared intensity difference/"
        "(2*range_variance)), centered on each requested pixel. Return row, col and "
        "filtered (weighted neighbor average).",
        [{"row":0,"col":0,"filtered":4/3}],
    ),
    "smoothed_total_variation_gradient_step": (
        20289,3,"hv.Raster",{"signal":[1,4,4,0],"epsilon":4,"rate":1.25},
        "Make one gradient-descent step on the smoothed one-dimensional total variation "
        "energy sum sqrt((x_(i+1)-x_i)^2+epsilon^2), using rate as step size. Assume there "
        "are no edges beyond the signal boundaries. Return index and updated in order.",
        [{"index":i,"updated":v} for i,v in enumerate([1.75,3.25,4-1.25/math.sqrt(2),1.25/math.sqrt(2)])],
    ),
    "phase_only_circular_registration": (
        20377,3,"hv.Raster",
        {"first":[[1,0,0],[0,0,0],[0,0,0]],"second":[[0,0,0],[0,0,1],[0,0,0]]},
        "Find circular shift of the second image relative to the first. Form the normalized "
        "cross-power spectrum second_fft times conjugate(first_fft), dividing each nonzero mode "
        "by its magnitude and setting vanishing modes to zero. Return shift_row and shift_col "
        "as the peak indices of the real inverse transform, and peak using inverse scaling 1/N.",
        [{"shift_row":1,"shift_col":2,"peak":1.}],
    ),
    "label_partition_variation_of_information": (
        20363,3,"hv.Image",
        {"truth":[[0,0],[1,1]],"candidate":[[0,1],[0,1]]},
        "Compare two equally sized raster label partitions via variation of information "
        "H(truth|candidate)+H(candidate|truth), using base-2 logarithms and uniform pixel weights. "
        "Return one row with variation_of_information_bits.",
        [{"variation_of_information_bits":2.}],
    ),
    "conservative_measure_preserving_remap": (
        20458,3,"meshgrid",
        {"old_edges":[0,1,3,5],"new_edges":[0,.5,2,4,5],"mean_density":[2,8,10]},
        "Each old interval has constant density. Remap to new cells by preserving the "
        "integral on each overlapping portion. Return cell (zero-based) and mean_density.",
        [{"cell":i,"mean_density":v} for i,v in enumerate([2.,6.,9.,10.])],
    ),
    "julia_complex_escape_iteration": (
        20433,3,"mandelbrot",
        {"parameter":[-1,0],"points":[[0,0],[1,0],[2,0],[0,2]],"max_iter":4},
        "For the supplied fixed complex parameter c, start z at each supplied complex point "
        "and iterate z <- z*z+c. Return point (zero-based) and first_escape (first 1-based "
        "update with absolute z strictly greater than two, or null if never reached).",
        [{"point":i,"first_escape":v} for i,v in enumerate([None,None,1,1])],
    ),
    "bezier_subdivision_arclength_brackets": (
        20326,3,"hv.Spline",{"control_points":[[0,0],[0,2],[2,2],[2,0]]},
        "Split the cubic Bezier curve at parameter 1/2 by the de Casteljau midpoint "
        "construction. Lower-bound arc length by summing the two segment chord lengths. "
        "Upper-bound by summing both new control polygon lengths. Return lower_length_bound "
        "and upper_length_bound.",
        [{"lower_length_bound":math.sqrt(13),"upper_length_bound":3+math.sqrt(2)}],
    ),
}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    output = parser.parse_args().output.resolve()
    if ROOT not in output.parents or output.exists():
        parser.error("Use a new output directory inside the project")
    validate_models(output,"raster_methods_reference.py",RECIPES)
