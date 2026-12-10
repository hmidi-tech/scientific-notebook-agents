"""Reference calculations for mechanics, measurement and numerical methods."""

import cmath
import json
import math
from pathlib import Path


def vector(rows, names):
    return [dict(zip(names, row, strict=True)) for row in rows]


def dot(left, right):
    return math.fsum(a*b for a, b in zip(left, right, strict=True))


def cross(left, right):
    a,b,c = left
    d,e,f = right
    return (b*f-c*e, c*d-a*f, a*e-b*d)


def scale(values, factor):
    return [factor*value for value in values]


def add(left, right):
    return [a+b for a,b in zip(left, right, strict=True)]


def subtract(left, right):
    return add(left, scale(right, -1))


def wrench_center_axis(data):
    force = [math.fsum(column) for column in zip(*(item[1] for item in data["point_forces"]), strict=True)]
    moments = [cross(point, force) for point, force in data["point_forces"]]
    moment = add(data["couple"], [math.fsum(column) for column in zip(*moments, strict=True)])
    position = scale(cross(force, moment), 1/dot(force, force))
    return vector([[*position, dot(force, moment)/dot(force, force)]], ("axis_x","axis_y","axis_z","pitch"))


def beam_shear_moment(data):
    length, loads = data["length"], data["loads"]
    right = math.fsum(x*load for x,load in loads)/length
    left = math.fsum(load for _,load in loads)-right
    return vector([
        [x, left-math.fsum(load for position,load in loads if position <= x),
         left*x-math.fsum(load*(x-position) for position,load in loads if position <= x)]
        for x in data["queries"]
    ], ("x","shear","moment"))


def rigid_body_angular_impulse(data):
    impulse = data["impulse"]
    velocity = add(data["velocity"], scale(impulse, 1/data["mass"]))
    angular = add(data["angular_velocity"], [moment/inertia for moment,inertia in zip(
        cross(data["offset"], impulse), data["inertia"], strict=True)])
    return vector([[*velocity,*angular]], ("vx","vy","vz","wx","wy","wz"))


def contact_friction_regime(data):
    results = []
    normal = data["weight"]*math.cos(math.radians(data["slope_degrees"]))
    down = data["weight"]*math.sin(math.radians(data["slope_degrees"]))
    for push in data["upslope_forces"]:
        residual = push-down
        if abs(residual) <= data["static_coefficient"]*normal:
            friction = -residual
            acceleration = 0.0
            sliding = False
        else:
            friction = -math.copysign(data["kinetic_coefficient"]*normal,residual)
            acceleration = (residual+friction)/data["mass"]
            sliding = True
        results.append([push, sliding, friction, acceleration])
    return vector(results, ("push","sliding","friction","acceleration"))


def bounded_muscle_recruitment(data):
    capacities = data["capacities"]
    arms = data["moment_arms"]
    demand = data["torque"]

    # Using normalized activation A, the KKT condition is A_i = min(1, lambda * r_i * F_i).
    leverages = [r*capacity for r,capacity in zip(arms, capacities, strict=True)]
    low, high = 0.0, 1/min(leverages)
    for _ in range(75):
        midpoint = (low+high)/2
        achieved = math.fsum(lever*min(1, midpoint*lever) for lever in leverages)
        if achieved < demand:
            low = midpoint
        else:
            high = midpoint
    activations = [min(1, high*lever) for lever in leverages]
    return vector([[i, activation, activation*maximum] for i,(activation,maximum) in
                   enumerate(zip(activations, capacities, strict=True))],
                  ("actuator","activation","force"))


def armijo_backtracking(data):
    def objective(x):
        return x**4/4+x*x/2
    results = []
    for x in data["initial_points"]:
        derivative = x**3+x
        step = data["initial_step"]
        count = 0
        while objective(x-step*derivative) > objective(x)-data["sufficient_decrease"]*step*derivative**2:
            step *= data["shrink_factor"]
            count += 1
        results.append([x,count,step,x-step*derivative])
    return vector(results, ("initial","reductions","step","next_point"))


def conjugate_gradient_iteration(data):
    def multiply(x):
        return [dot(row, x) for row in data["matrix"]]

    position = list(data["initial"])
    residual = subtract(data["rhs"], multiply(position))
    direction = residual.copy()
    rows = []
    for iteration in range(1, data["iterations"]+1):
        squared = dot(residual, residual)
        applied = multiply(direction)
        alpha = squared/dot(direction, applied)
        position = add(position, scale(direction, alpha))
        residual = subtract(residual, scale(applied, alpha))
        beta = dot(residual, residual)/squared
        direction = add(residual, scale(direction, beta))
        rows.append([iteration, *position, math.sqrt(dot(residual, residual))])
    return vector(rows, ("iteration","x","y","residual_norm"))


def rotation_log_body_rate(data):
    rows = []
    for i,(first,second) in enumerate(zip(data["orientations"], data["orientations"][1:])):
        relative = [[dot(column_a,column_b) for column_b in zip(*second, strict=True)]
                    for column_a in zip(*first, strict=True)]
        cosine = (math.fsum(relative[j][j] for j in range(3))-1)/2
        angle = math.acos(max(-1,min(1,cosine)))
        skew = [relative[2][1]-relative[1][2], relative[0][2]-relative[2][0],
                relative[1][0]-relative[0][1]]
        factor = (angle/math.sin(angle) if angle else 1)/(2*data["dt"])
        rows.append([i,*scale(skew,factor)])
    return vector(rows, ("interval","wx","wy","wz"))


def radial_lens_undistortion(data):
    rows = []
    for i,(x,y) in enumerate(data["distorted"]):
        radius = math.hypot(x,y)
        lower, upper = 0.0,radius
        for _ in range(60):
            middle = (lower+upper)/2
            predicted = middle*(1+data["coefficient"]*middle**2)
            if predicted < radius:
                lower = middle
            else:
                upper = middle
        factor = (lower+upper)/(2*radius) if radius else 1
        rows.append([i,x*factor,y*factor])
    return vector(rows, ("point","x","y"))


def rigid_body_gyroscopic_torque(data):
    w, alpha, inertia = data["omega"],data["alpha"],data["inertia"]
    momentum = [i*value for i,value in zip(inertia,w,strict=True)]
    derivative = [i*value for i,value in zip(inertia,alpha,strict=True)]
    return vector([add(derivative,cross(w,momentum))], ("tx","ty","tz"))


def frenet_torsion(data):
    rows = []
    for i,(first, second, third) in enumerate(data["derivatives"]):
        normal = cross(first,second)
        rows.append([i,dot(normal,third)/dot(normal,normal)])
    return vector(rows, ("point","torsion"))


def force_platform_jump_impulse(data):
    mass = data["mass"]
    net = [force-mass*data["gravity"] for force in data["forces"]]
    impulse = math.fsum((after+before)/2*(t1-t0) for before,after,t0,t1 in
                       zip(net,net[1:],data["times"],data["times"][1:]))
    departure = impulse/mass
    return vector([[impulse,departure,departure**2/(2*data["gravity"])]],
                  ("net_impulse","takeoff_velocity","height_gain"))


def collision_restitution(data):
    a,b = data["masses"]
    u,v = data["velocities"]
    impulse = (u-v)*(1+data["restitution"])/(1/a+1/b)
    first,second = u-impulse/a,v+impulse/b
    delta_energy = (a*(u*u-first*first)+b*(v*v-second*second))/2
    return vector([[first,second,delta_energy]], ("velocity_a","velocity_b","energy_lost"))


def polyphase_resampling(data):
    samples, taps = data["signal"], data["taps"]
    up, down = data["up"], data["down"]
    rows = []
    for k in range(data["outputs"]):
        high_rate_index = k*down
        result = math.fsum(sample*taps[high_rate_index-j*up] for j,sample in enumerate(samples)
                           if 0 <= high_rate_index-j*up < len(taps))
        rows.append([k,result])
    return vector(rows, ("index","value"))


def peak_topographic_prominence(data):
    signal = data["signal"]
    result = []
    for peak in range(1,len(signal)-1):
        height = signal[peak]
        if not (height > signal[peak-1] and height > signal[peak+1]):
            continue

        def base(side):
            minimum = height
            for i in side:
                if signal[i] > height:
                    break
                minimum = min(signal[i],minimum)
            return minimum

        contour = max(base(range(peak-1,-1,-1)),base(range(peak+1,len(signal))))
        result.append([peak,height-contour])
    return vector(result, ("peak","prominence"))


def weighted_discrete_gram_schmidt(data):
    def inner(a,b):
        return math.fsum(weight*x*y for x,y,weight in zip(a,b,data["weights"],strict=True))
    basis = []
    for column in data["columns"]:
        residual = column
        for previous in basis:
            residual = subtract(residual, scale(previous,inner(previous,residual)))
        basis.append(scale(residual,1/math.sqrt(inner(residual,residual))))
    return vector([[i,j,value] for i,column in enumerate(basis) for j,value in enumerate(column)],
                  ("basis","sample","value"))


def barycentric_interpolation(data):
    x,y = data["nodes"],data["values"]
    weights = [1/math.prod(value-other for j,other in enumerate(x) if i!=j) for i,value in enumerate(x)]
    result = []
    for query in data["queries"]:
        if query in x:
            fitted = y[x.index(query)]
        else:
            terms = [weight/(query-value) for weight,value in zip(weights,x,strict=True)]
            fitted = dot(terms,y)/math.fsum(terms)
        result.append([query,fitted])
    return vector(result, ("x","value"))


def characteristic_yee_dispersion(data):
    speed,courant = data["speed"],data["courant"]
    rows = []
    for wave in data["cells_per_wavelength"]:
        phase = math.pi/wave
        numerical = speed*math.asin(courant*math.sin(phase))/(courant*phase)
        group = speed*math.cos(phase)/math.sqrt(1-(courant*math.sin(phase))**2)
        rows.append([wave,numerical,group])
    return vector(rows, ("cells_per_wavelength","phase_speed","group_speed"))


def discrete_poisson_jacobi(data):
    grid = data["initial"]
    source = data["source"]
    n = len(grid)
    for _ in range(data["sweeps"]):
        updated = [row.copy() for row in grid]
        for i in range(1,n-1):
            for j in range(1,len(grid[i])-1):
                updated[i][j] = (grid[i-1][j]+grid[i+1][j]+grid[i][j-1]+grid[i][j+1]
                                 +data["spacing"]**2*source[i-1][j-1])/4
        grid = updated
    return vector([[i,j,val] for i,row in enumerate(grid[1:-1],1)
                   for j,val in enumerate(row[1:-1],1)], ("row","column","potential"))


def complex_permittivity_attenuation(data):
    rows = []
    for i,(real,imag) in enumerate(data["relative_permittivity"]):
        index = cmath.sqrt(complex(real,imag))
        distance = data["thickness"]
        wave_number = math.tau/data["vacuum_wavelength"]
        rows.append([i,index.real,index.imag,math.exp(-2*wave_number*index.imag*distance)])
    return vector(rows, ("sample","index_real","index_imag","power_fraction"))


def antithetic_mc_integral(data):
    degree = data["degree"]
    estimates = [(u**degree+(1-u)**degree)/2 for u in data["uniforms"]]
    average = math.fsum(estimates)/len(estimates)
    stderr = math.sqrt(math.fsum((term-average)**2 for term in estimates)/(len(estimates)*(len(estimates)-1)))
    return vector([[average,stderr]], ("integral","standard_error"))


def smolyak_sparse_grid(data):
    width = 1/math.sqrt(3)
    # Level-two Smolyak rule in two dimensions: I_1 x I_2 + I_2 x I_1 - I_1 x I_1.
    def evaluate(x,y):
        return math.fsum(coef*x**i*y**j for i,j,coef in data["terms"])
    value = math.fsum(2*evaluate(x,y) for x,y in ((0,width),(0,-width),(width,0),(-width,0))) -4*evaluate(0,0)
    return vector([[value]], ("integral",))


def newmark_implicit_step(data):
    position, velocity, acceleration = data["position"], data["velocity"], data["acceleration"]
    dt, m, c, k = data["dt"],data["mass"],data["damping"],data["stiffness"]
    rows = []
    for i,force in enumerate(data["end_forces"],1):
        predict_x = position+dt*velocity+dt**2*acceleration/4
        predict_v = velocity+dt*acceleration/2
        acceleration = (force-c*predict_v-k*predict_x)/(m+c*dt/2+k*dt**2/4)
        position = predict_x+dt**2*acceleration/4
        velocity = predict_v+dt*acceleration/2
        rows.append([i,position,velocity,acceleration])
    return vector(rows, ("step","position","velocity","acceleration"))


def rigid_motion_instant_center(data):
    rows = []
    for i,(x,y,vx,vy,omega) in enumerate(data["snapshots"]):
        rows.append([i,x-vy/omega,y+vx/omega])
    return vector(rows, ("index","x","y"))


def main():
    data = json.loads(Path("benchmark/datasets/model.json").read_text())
    name = json.loads(Path("computation.json").read_text())["method"]
    method = METHODS[name]
    output = Path("pred_results/result.json")
    output.parent.mkdir(exist_ok=True)
    output.write_text(json.dumps(method(data), allow_nan=False))


METHODS = {
    method.__name__: method for method in (
        wrench_center_axis, beam_shear_moment, rigid_body_angular_impulse,
        contact_friction_regime, bounded_muscle_recruitment, armijo_backtracking,
        conjugate_gradient_iteration, rotation_log_body_rate, radial_lens_undistortion,
        rigid_body_gyroscopic_torque, frenet_torsion, force_platform_jump_impulse,
        collision_restitution, polyphase_resampling, peak_topographic_prominence,
        weighted_discrete_gram_schmidt, barycentric_interpolation, characteristic_yee_dispersion,
        discrete_poisson_jacobi, complex_permittivity_attenuation, antithetic_mc_integral,
        smolyak_sparse_grid, newmark_implicit_step, rigid_motion_instant_center,
    )
}

if __name__ == "__main__":
    main()
