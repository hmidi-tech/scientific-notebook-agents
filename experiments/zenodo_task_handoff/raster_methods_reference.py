"""Reference algorithms for gridded fields and image diagnostics."""

import cmath
import json
import math
from collections import Counter, deque
from itertools import product
from pathlib import Path
from statistics import mean


def read_cells(matrix):
    return {(i,j):x for i,row in enumerate(matrix) for j,x in enumerate(row)}


def otsu(data):
    hist = Counter(x for row in data["image"] for x in row)
    total = sum(hist.values())
    cumulative = weighted = 0
    input_mean = sum(x*n for x,n in hist.items())/total
    best = (-1,None)
    for x,n in sorted(hist.items())[:-1]:
        cumulative += n
        weighted += n*x
        u = cumulative/total
        score = (weighted/total-u*input_mean)**2/(u*(1-u))
        if score>best[0]:
            best = score,x
    return [{"threshold":best[1],"between_class_variance":best[0]}]


def adaptive_contrast(data):
    cells = read_cells(data["image"])
    output = []
    for i,j in map(tuple,data["locations"]):
        valid = [cells[a,b] for a,b in product(range(i-1,i+2),range(j-1,j+2)) if (a,b) in cells]
        average = mean(valid)
        mse = mean((x-average)**2 for x in valid)
        output.append({"row":i,"col":j,"local_z":(cells[i,j]-average)/math.sqrt(mse) if mse else 0.0})
    return output


def area_table(data):
    width = len(data["image"][0])
    table = [[0]*(width+1)]
    for row in data["image"]:
        accumulated = 0
        sums = [0]
        for j,value in enumerate(row):
            accumulated += value
            sums.append(accumulated+table[-1][j+1])
        table.append(sums)
    return [{"query":i,"sum":table[c][d]-table[a][d]-table[c][b]+table[a][b]}
            for i,(a,b,c,d) in enumerate(data["rectangles"])]


def glcm(data):
    pairs = Counter((a,b) for row in data["image"] for a,b in zip(row,row[1:]))
    total = sum(pairs.values())
    normalized = {(a,b):c/total for (a,b),c in pairs.items()}
    contrast = math.fsum(p*(a-b)**2 for (a,b),p in normalized.items())
    energy = math.fsum(p*p for p in normalized.values())
    return [{"contrast":contrast,"angular_second_moment":energy,
             "homogeneity":math.fsum(p/(1+abs(a-b)) for (a,b),p in normalized.items())}]


def ssim(data):
    first,second = [[x for row in data[name] for x in row] for name in ("first","second")]
    a,b = mean(first),mean(second)
    dx,dy = [x-a for x in first],[y-b for y in second]
    c1,c2 = data["constants"]
    intensity = (2*a*b+c1)/(a*a+b*b+c1)
    structure = (2*mean(x*y for x,y in zip(dx,dy))+c2)/(mean(x*x for x in dx)+mean(y*y for y in dy)+c2)
    return [{"global_ssim":intensity*structure}]


def centered_axis(data):
    x0,y0 = [mean(col) for col in zip(*data["points"])]
    pts = [(x-x0,y-y0) for x,y in data["points"]]
    mm = [math.fsum(a*b for a,b in zip(first,second)) for first,second in
          (([x for x,_ in pts],[x for x,_ in pts]),([x for x,_ in pts],[y for _,y in pts]),
           ([y for _,y in pts],[y for _,y in pts]))]
    xx,xy,yy = mm
    return [{"orientation_deg":math.degrees(math.atan2(2*xy,xx-yy)/2)%180,
             "anisotropy":math.hypot(xx-yy,2*xy)/(xx+yy)}]


def border_neighbors(node):
    i,j = node
    return ((i-1,j),(i+1,j),(i,j-1),(i,j+1))


def component_sizes(nodes):
    pending = set(nodes)
    result = []
    while pending:
        root = pending.pop()
        queue = deque([root])
        group = {root}
        while queue:
            for neighbor in border_neighbors(queue.popleft()):
                if neighbor in pending:
                    queue.append(neighbor)
                    group.add(neighbor)
                    pending.remove(neighbor)
        result.append(group)
    return result


def raster_holes(data):
    mask = data["mask"]
    interior = read_cells(mask)
    rows,cols = len(mask),len(mask[0])
    padded = set(product(range(-1,rows+1),range(-1,cols+1)))
    foreground = {pos for pos,value in interior.items() if value}
    components = len(component_sizes(foreground))
    holes = len(component_sizes(padded-foreground))-1
    return [{"components":components,"holes":holes,"euler_number":components-holes}]


def opening(data):
    mask = {p for p,value in read_cells(data["mask"]).items() if value}
    kernel = ((0,0),(-1,0),(1,0),(0,-1),(0,1))
    centers = {(i,j) for i,j in mask if all((i+a,j+b) in mask for a,b in kernel)}
    opened = {(i+a,j+b) for i,j in centers for a,b in kernel}
    return [{"row":i,"col":j} for i,j in sorted(opened)]


def boundary_distance(data):
    mask = {p for p,value in read_cells(data["mask"]).items() if value}
    todo = deque((node,1) for node in mask if any(p not in mask for p in border_neighbors(node)))
    distance = dict(todo)
    while todo:
        node,old = todo.popleft()
        for neighbor in border_neighbors(node):
            if neighbor in mask and neighbor not in distance:
                distance[neighbor] = old+1
                todo.append((neighbor,old+1))
    return [{"row":i,"col":j,"distance":distance[i,j]} for i,j in sorted(distance)]


def isoline(data):
    output = []
    for i,(a,b) in enumerate(zip(data["profile"],data["profile"][1:])):
        level = data["level"]
        if (a < level <= b) or (b < level <= a):
            output.append({"left":i,"crossing":i+(level-a)/(b-a),
                           "direction":"rising" if a<b else "falling"})
    return output


def bilinear_saddle(data):
    a,b,c,d = data["corners"]
    delta = a-b-c+d
    x = (a-c)/delta
    y = (a-b)/delta
    value = a+x*(b-a)+y*(c-a)+x*y*delta
    return [{"x":x,"y":y,"value":value}]


def marching_squares(data):
    nw,ne,sw,se = data["corners"]
    threshold = data["threshold"]
    intersection = {
        "north":((threshold-nw)/(ne-nw),0.0),
        "east":(1.0,(threshold-ne)/(se-ne)),
        "south":((threshold-sw)/(se-sw),1.0),
        "west":(0.0,(threshold-nw)/(sw-nw)),
    }
    # The prescribed center-value decision disambiguates the checkerboard case.
    mean_above = mean((nw,ne,sw,se))>=threshold
    if (nw>=threshold)==mean_above:
        pairs = (("east","north"),("south","west"))
    else:
        pairs = (("east","south"),("north","west"))
    return [{"edge_1":u,"edge_2":v,"x1":intersection[u][0],"y1":intersection[u][1],
             "x2":intersection[v][0],"y2":intersection[v][1]} for u,v in pairs]


def bilateral(data):
    cells = read_cells(data["image"])
    rows = []
    for i,j in map(tuple,data["locations"]):
        origin = cells[i,j]
        weights = []
        for a,b in product(range(i-1,i+2),range(j-1,j+2)):
            if (a,b) in cells:
                intensity = cells[a,b]
                cost = ((a-i)**2+(b-j)**2)/data["spatial_variance"] + (intensity-origin)**2/data["range_variance"]
                weights.append((math.exp(-cost/2),intensity))
        rows.append({"row":i,"col":j,"filtered":sum(w*x for w,x in weights)/sum(w for w,x in weights)})
    return rows


def softened(data):
    differences = [b-a for a,b in zip(data["signal"],data["signal"][1:])]
    gradient = [d/math.hypot(d,data["epsilon"]) for d in differences]
    gradient = [0,*gradient,0]
    return [{"index":i,"updated":x+data["rate"]*(right-left)}
            for i,(x,left,right) in enumerate(zip(data["signal"],gradient,gradient[1:]))]


def phase_only(data):
    first,second = data["first"],data["second"]
    h,w = len(first),len(first[0])
    grid = list(product(range(h),range(w)))

    def dft(table,k,l):
        return sum(table[i][j]*cmath.exp(-1j*math.tau*(k*i/h+l*j/w)) for i,j in grid)

    spectrum = {}
    for k,l in grid:
        c = dft(second,k,l)*dft(first,k,l).conjugate()
        spectrum[k,l] = c/abs(c) if abs(c)>1e-10 else 0
    values = {}
    for i,j in grid:
        values[i,j] = (sum(v*cmath.exp(1j*math.tau*(k*i/h+l*j/w))
                           for (k,l),v in spectrum.items())/(h*w)).real
    i,j = max(grid,key=values.__getitem__)
    return [{"shift_row":i,"shift_col":j,"peak":values[i,j]}]


def entropy_regions(data):
    hist = Counter((int(a),int(b)) for x,y in zip(data["truth"],data["candidate"]) for a,b in zip(x,y))
    p, q = Counter(),Counter()
    total = sum(hist.values())
    for (a,b),count in hist.items():
        p[a] += count
        q[b] += count
    loss = math.fsum(-c/total*math.log2(c*c/(p[a]*q[b])) for (a,b),c in hist.items())
    return [{"variation_of_information_bits":loss}]


def conservative_remap(data):
    old_edges, new_edges = data["old_edges"], data["new_edges"]
    source = list(zip(old_edges,old_edges[1:],data["mean_density"]))
    result = []
    for i,(a,b) in enumerate(zip(new_edges,new_edges[1:])):
        mass = math.fsum(max(0,min(b,y)-max(a,x))*density for x,y,density in source)
        result.append({"cell":i,"mean_density":mass/(b-a)})
    return result


def julia_escape(data):
    c = complex(*data["parameter"])
    result = []
    for i,(a,b) in enumerate(data["points"]):
        z = complex(a,b)
        for k in range(1,data["max_iter"]+1):
            z = z*z+c
            if abs(z)>2:
                break
        else:
            k = None
        result.append({"point":i,"first_escape":k})
    return result


def bezier_length_bounds(data):
    p0,p1,p2,p3 = data["control_points"]

    def blend(a,b):
        return tuple((x+y)/2 for x,y in zip(a,b))

    da,db,dc = blend(p0,p1),blend(p1,p2),blend(p2,p3)
    ea,eb = blend(da,db),blend(db,dc)
    mid = blend(ea,eb)
    lower = math.dist(p0,mid)+math.dist(mid,p3)
    upper = sum(math.dist(a,b) for a,b in ((p0,da),(da,ea),(ea,mid),(mid,eb),(eb,dc),(dc,p3)))
    return [{"lower_length_bound":lower,"upper_length_bound":upper}]


METHODS = {
    "otsu_between_class_segmentation": otsu,
    "local_adaptive_contrast_standardization": adaptive_contrast,
    "summed_area_rectangle_queries": area_table,
    "gray_level_cooccurrence_texture": glcm,
    "global_structural_similarity_index": ssim,
    "raster_foreground_principal_axis": centered_axis,
    "digital_euler_characteristic_holes": raster_holes,
    "cross_structuring_element_opening": opening,
    "manhattan_foreground_distance_transform": boundary_distance,
    "linearly_interpolated_isoline_crossings": isoline,
    "bilinear_patch_critical_saddle": bilinear_saddle,
    "marching_squares_checkerboard_pairing": marching_squares,
    "bilateral_edge_preserving_filter": bilateral,
    "smoothed_total_variation_gradient_step": softened,
    "phase_only_circular_registration": phase_only,
    "label_partition_variation_of_information": entropy_regions,
    "conservative_measure_preserving_remap": conservative_remap,
    "julia_complex_escape_iteration": julia_escape,
    "bezier_subdivision_arclength_brackets": bezier_length_bounds,
}


def main():
    method = json.loads(Path("computation.json").read_text())["method"]
    inputs = json.loads(Path("benchmark/datasets/model.json").read_text())
    output = Path("pred_results/result.json")
    output.parent.mkdir(exist_ok=True)
    output.write_text(json.dumps(METHODS[method](inputs), allow_nan=False))


if __name__ == "__main__":
    main()
