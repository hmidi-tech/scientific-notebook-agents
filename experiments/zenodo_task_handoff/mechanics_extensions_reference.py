"""Reference calculations for signal processing, dynamics and circuits."""

import cmath
import json
import math
from pathlib import Path


def row(keys, *values):
    return dict(zip(keys.split(), values, strict=True))


def dynamic_time_warping(data):
    first, second = data["first"], data["second"]
    previous = [0]+[math.inf]*len(second)
    for x in first:
        current = [math.inf]
        for j,y in enumerate(second,1):
            current.append(abs(x-y)+min(current[-1],previous[j],previous[j-1]))
        previous = current
    return [row("distance", previous[-1])]


def haar_detail_energy(data):
    signal = data["signal"]
    result = []
    for i in range(1,data["levels"]+1):
        low, high = [], []
        for left,right in zip(signal[::2], signal[1::2], strict=True):
            low.append((left+right)/math.sqrt(2))
            high.append((left-right)/math.sqrt(2))
        result.append(row("level detail_energy approximation_energy",i,
                          math.fsum(x*x for x in high),math.fsum(x*x for x in low)))
        signal = low
    return result


def hilbert_envelope(data):
    signal = data["signal"]
    n = len(signal)
    unit = cmath.exp(2j*math.pi/n)
    terms = [sum(x*unit**(-k*j) for j,x in enumerate(signal)) for k in range(n//2+1)]
    factors = [1] + [2]*((n-1)//2) + ([1] if n%2==0 else [])
    result = []
    for j in range(n):
        analytic = sum(weight*term*unit**(k*j) for k,(weight,term)
                       in enumerate(zip(factors, terms, strict=True)))/n
        result.append(row("index quadrature envelope",j,analytic.imag,abs(analytic)))
    return result


def forward_backward_ema_periodic(data):
    gain = data["memory"]
    values = data["signal"]
    n = len(values)

    def pass_once(samples):
        return [math.fsum(gain**k*samples[(j-k)%n] for k in range(n))*(1-gain)/(1-gain**n)
                for j in range(n)]

    result = pass_once(pass_once(values)[::-1])[::-1]
    return [row("index value",i,x) for i,x in enumerate(result)]


def allan_two_sample_deviation(data):
    n = len(data["rates"])
    result = []
    for width in data["cluster_sizes"]:
        means = [math.fsum(data["rates"][i:i+width])/width for i in range(0,n-width+1,width)]
        result.append(row("cluster_size allan_deviation",width,
                          math.sqrt(math.fsum((b-a)**2 for a,b in zip(means,means[1:]))/(2*(len(means)-1)))))
    return result


def area_work_hysteresis(data):
    integral = math.fsum((p[1]+q[1])*(q[0]-p[0])/2 for p,q in
                         zip(data["loop"],data["loop"][1:]+data["loop"][:1],strict=True))
    return [row("work dissipated_energy",integral,abs(integral))]


def polar_deformation_stretch_2d(data):
    a,b,c,d = data["matrix"]
    angle = math.atan2(c-b,a+d)
    cosine,sine = math.cos(angle),math.sin(angle)
    return [row("angle_degrees u_xx u_xy u_yy",math.degrees(angle),cosine*a+sine*c,
                cosine*b+sine*d,-sine*b+cosine*d)]


def plane_stress_von_mises(data):
    factor = data["young"]/(1-data["poisson"]**2)
    nu = data["poisson"]
    result = []
    for i,(ex,ey,gxy) in enumerate(data["strains"]):
        sx, sy, tau = factor*(ex+nu*ey),factor*(ey+nu*ex),factor*(1-nu)*gxy/2
        result.append(row("index stress_x stress_y shear von_mises",i,sx,sy,tau,
                          math.sqrt(sx*sx+sy*sy-sx*sy+3*tau*tau)))
    return result


def triangular_element_stiffness(data):
    (x1,y1),(x2,y2),(x3,y3) = data["vertices"]
    twice_area = (x2-x1)*(y3-y1)-(x3-x1)*(y2-y1)
    b = [y2-y3,y3-y1,y1-y2]
    c = [x3-x2,x1-x3,x2-x1]
    x = [value for bi in b for value in (bi,0)]
    y = [value for ci in c for value in (0,ci)]
    xy = [value for bi,ci in zip(b,c,strict=True) for value in (ci,bi)]
    nu = data["poisson"]
    factor = data["young"]*data["thickness"]/(2*twice_area*(1-nu**2))
    return [row("row column stiffness",i,j,factor*(x[i]*x[j]+y[i]*y[j]+nu*(x[i]*y[j]+y[i]*x[j])
                                                  +(1-nu)*xy[i]*xy[j]/2))
            for i,j in data["matrix_indices"]]


def cantilever_piecewise_deflection(data):
    anchor = data["load_position"]
    rigidity = data["rigidity"]
    return [row("x deflection",x,data["load"]*u*u*(3*v-u)/(6*rigidity))
            for x in data["queries"] for u,v in [(min(anchor,x),max(anchor,x))]]


def linkage_inverse_kinematics(data):
    a,b = data["lengths"]
    result = []
    for i,(x,y) in enumerate(data["targets"]):
        cosine = (x*x+y*y-a*a-b*b)/(2*a*b)
        reachable = -1<=cosine<=1
        if reachable:
            elbow = math.acos(cosine)
            shoulder = math.atan2(y,x)-math.atan2(b*math.sin(elbow),a+b*math.cos(elbow))
            shoulder,elbow = math.degrees(shoulder),math.degrees(elbow)
        else:
            shoulder,elbow = None,None
        result.append(row("point reachable shoulder_degrees elbow_degrees",i,reachable,shoulder,elbow))
    return result


def support_polygon_margin_rectangle(data):
    (_,y_low),(x_high,_),(_,y_high),(x_low,_) = data["vertices"]
    result = []
    for i,(x,y) in enumerate(data["projected_centers"]):
        outside_x = max(x_low-x,0,x-x_high)
        outside_y = max(y_low-y,0,y-y_high)
        margin = (-math.hypot(outside_x,outside_y) if outside_x or outside_y else
                  min(x-x_low,x_high-x,y-y_low,y_high-y))
        result.append(row("index stability_margin",i,margin))
    return result


def stormer_verlet_harmonic(data):
    x,v = data["initial"]
    k,dt = data["stiffness"], data["dt"]
    result = []
    for i in range(1,data["steps"]+1):
        half = v-k*x*dt/2
        x += half*dt
        v = half-k*x*dt/2
        result.append(row("step position velocity",i,x,v))
    return result


def damped_vibration_log_decrement(data):
    result = []
    for i,(first,last,cycles,period) in enumerate(data["measurements"]):
        decrement = math.log(first/last)/cycles
        damping = decrement/math.hypot(decrement,math.tau)
        natural = math.tau/(period*math.sqrt(1-damping*damping))
        result.append(row("trial damping_ratio natural_omega",i,damping,natural))
    return result


def scalar_kalman_filter(data):
    state = data["initial_mean"]
    variance = data["initial_variance"]
    a,h = data["transition"],data["observation"]
    result = []
    for i,z in enumerate(data["observed"]):
        predicted = a*state
        prediction_variance = a*a*variance+data["process_variance"]
        innovation = z-h*predicted
        gain = h*prediction_variance/(h*h*prediction_variance+data["measurement_variance"])
        state = predicted+gain*innovation
        variance = (1-gain*h)*prediction_variance
        result.append(row("step innovation estimate variance",i,innovation,state,variance))
    return result


def finite_horizon_lqr(data):
    a,b,q,r = [data[key] for key in ("transition","actuation","state_cost","control_cost")]
    future = data["terminal_cost"]
    result = []
    for t in reversed(range(data["steps"])):
        gain = a*b*future/(r+b*b*future)
        current = q+r*gain**2+future*(a-b*gain)**2
        result.append(row("step feedback cost_curvature",t,gain,current))
        future = current
    return result[::-1]


def nodal_floating_source(data):
    n = 3
    matrix = [[0.0]*n for _ in range(n)]
    for i,j,g in data["conductance"]:
        if i:
            matrix[i-1][i-1] += g
        if j:
            matrix[j-1][j-1] += g
        if i and j:
            matrix[i-1][j-1] -= g
            matrix[j-1][i-1] -= g
    matrix[0][2] = matrix[2][0] = 1
    matrix[1][2] = matrix[2][1] = -1
    rhs = [*data["current_injections"],data["voltage_difference"]]
    for i in range(n):
        pivot = matrix[i][i]
        for j in range(i+1,n):
            scale = matrix[j][i]/pivot
            matrix[j] = [b-scale*a for a,b in zip(matrix[i],matrix[j],strict=True)]
            rhs[j] -= scale*rhs[i]
    solution = [0.0]*n
    for i in reversed(range(n)):
        solution[i] = (rhs[i]-math.fsum(matrix[i][j]*solution[j] for j in range(i+1,n)))/matrix[i][i]
    return [row("voltage_1 voltage_2 source_current",*solution)]


def delta_to_wye_resistance(data):
    ab,bc,ca = data["delta"]
    total = ab+bc+ca
    return [row("a b c",ab*ca/total,ab*bc/total,bc*ca/total)]


def cubic_hurwitz_threshold(data):
    result = []
    for i,(a,b,c,d) in enumerate(data["coefficients"]):
        margin = b*c-a*d
        stable = min(a,b,c,d)>0 and margin>0
        result.append(row("index hurwitz_margin stable",i,margin,stable))
    return result


def rl_periodic_switching(data):
    lo,hi = data["dc_currents"]
    down,up = data["low_duration"],data["high_duration"]
    low_memory = math.exp(-down/data["tau"])
    high_memory = math.exp(-up/data["tau"])
    minimum = (lo*(1-low_memory)+low_memory*hi*(1-high_memory))/(1-low_memory*high_memory)
    maximum = hi*(1-high_memory)+high_memory*minimum
    return [row("low_current high_current ripple",minimum,maximum,maximum-minimum)]


def ac_shunt_compensation(data):
    voltage,p,q,f = [data[key] for key in ("rms_voltage","real_power","inductive_vars","frequency")]
    return [row("capacitance before_current after_current",q/(math.tau*f*voltage*voltage),
                math.hypot(p,q)/voltage,p/voltage)]


def deterministic_halton_design(data):
    def radical(n,base):
        value,weight = 0.0,1/base
        while n:
            n,digit = divmod(n,base)
            value += digit*weight
            weight /= base
        return value
    a,b = data["bases"]
    return [row("index x y",n,radical(n,a),radical(n,b)) for n in data["indices"]]


METHODS = {
    method.__name__: method for method in (
        dynamic_time_warping, haar_detail_energy, hilbert_envelope,
        forward_backward_ema_periodic, allan_two_sample_deviation, area_work_hysteresis,
        polar_deformation_stretch_2d, plane_stress_von_mises, triangular_element_stiffness,
        cantilever_piecewise_deflection, linkage_inverse_kinematics,
        support_polygon_margin_rectangle, stormer_verlet_harmonic, damped_vibration_log_decrement,
        scalar_kalman_filter, finite_horizon_lqr, nodal_floating_source, delta_to_wye_resistance,
        cubic_hurwitz_threshold, rl_periodic_switching, ac_shunt_compensation,
        deterministic_halton_design,
    )
}


def main():
    data = json.loads(Path("benchmark/datasets/model.json").read_text())
    name = json.loads(Path("computation.json").read_text())["method"]
    destination = Path("pred_results/result.json")
    destination.parent.mkdir(exist_ok=True)
    destination.write_text(json.dumps(METHODS[name](data), allow_nan=False))


if __name__ == "__main__":
    main()
