# `df94526` cluster sweep plan

**Start both nodes together. Give `jtl110cpu2` exclusively to Exp6 with `--workers 1`. Run the other five experiments on `jtl110cpu`.** They expose at most **97 concurrent compute workers** combined, plus six mostly waiting Python coordinators. Their combined peak-RAM planning allowance is **196 GiB**, comfortably within the 477 GB node.

**Budget 1.5–6 hours for the sweep and request an 8-hour allocation.** Exp6 sets the expected completion time. A local extrapolation from one full-size query at each of its three scales gives **2.2 hours** for its canonical six instances. The ranges below allow for different CPUs, query difficulty, sparse-factor fill, and contention on the throughput node. The full cluster sweep was not run.

## Full grids and resource estimates

RAM is the **estimated peak for the entire invocation** at the listed worker count. The high end is a planning allowance.

| Experiment | Exact default `--full` grid at `df94526` | `--workers` | Estimated wall | Peak RAM | Restart unit |
|---|---|---:|---:|---:|---|
| Coupled lower bound | **10 seed jobs**. Four U-corridor × 4 queries at 15k steps, four fulfillment × 8 at 240k, two cave × 8 at 460k. **64 queries** | 10 | 4–15 min | 4–12 GiB | Whole invocation |
| Exp5 fulfillment | **30 jobs**. Five configurations × six budgets `{100k, 240k, 500k, 1M, 2.5M, 5M}`. One logging stream, 16 queries per job | 30 | 2–10 min | 10–32 GiB | Configuration × budget |
| Exp5 bottleneck 3D | **12 jobs**. Three configurations × four budgets `{230k, 460k, 1M, 2.5M}`. One logging stream, 24 queries per job | 12 | 12–45 min | 12–50 GiB | Configuration × budget |
| Exp6 PQ crossover | **6 serial instances**. Two seeds each for fulfillment, 38³ cave, and 47³ cave. Respectively 240k/460k/900k steps and 16/24/24 queries per seed. **128 queries × 5 arms = 640 arm evaluations** | **1** | **1.5–6 h** | 3–10 GiB | All six instances |
| Exp7 calibration | **3 prefix jobs, then 33 arm jobs**. Each environment has five reference arms plus two tracks × three κ values `{1.25, 1.5, 2.0}`. Smooth 3D, fulfillment, and cliff use 460k/240k/60k steps and 24/16/24 queries | 33, effective **3 → 33** | 10–45 min | 20–70 GiB | Prefix or individual arm |
| Exp8 structural row | **8 seed jobs**. Four fulfillment × 16 queries at 240k steps, four 38³ cave × 24 at 460k. **160 queries**, four methods in both PQ and full-resolution modes | 8 | 25–90 min | 8–26 GiB | Whole invocation |
| Exp9 Sioux Falls | **4 logging-seed jobs**, seeds 9000–9003 × 240k steps × 16 queries. **64 queries**. Each seed evaluates six methods | 4 | 3–12 min | 1.5–6 GiB | Whole invocation |

**106 work units in total**, counting Exp7’s prefixes and Exp6’s serial instances. Exp7’s `total_arm_jobs` correctly reports **33**. Exp9 fixes arm parallelism at one when multiple seeds are present, so raising `--workers` above four buys nothing. Exp6’s amortization grid through `K=500` is computed from timings and adds zero solver jobs. [Lower grid](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/df94526/learned_portal_phase3/or_r1_upgrades/coupled_lower_bound.py#L1581) · [Exp5 grid](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/df94526/learned_portal_phase3/or_r1_upgrades/exp5_sample_scaling.py#L449) · [Exp6 grid](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/df94526/learned_portal_phase3/or_r1_upgrades/exp6_pq_scale_crossover.py#L1020) · [Exp7 phases](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/df94526/learned_portal_phase3/or_r1_upgrades/exp7_nonoracle_calibration.py#L936) · [Exp8 grid](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/df94526/learned_portal_phase3/or_r1_upgrades/exp8_struct_row_planner.py#L892) · [Exp9 concurrency](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/df94526/learned_portal_phase3/or_r1_upgrades/exp9_sioux_falls_network.py#L999)

**Measurement basis.** Local one- or two-query sizing probes used full geometries and logging budgets. The highest-budget Exp5 workers reached **0.55 GiB** for fulfillment and **2.84 GiB** for 3D. The Exp7 smooth-3D probe reached **1.59 GiB**, Exp8 cave **1.62 GiB**, and Exp9 **0.34 GiB**. Exp6 reached **2.99 GiB** at 47³. Its first five-arm query took approximately **9, 58, and 93 seconds** at the three scales, after setup. These were workstation sizing probes under load. A previous local full lower-bound run recorded **287 seconds**. [Prior full lower-bound report](/tmp/or-r1-round11-full-lower/coupled_lower_and_prop5_report.md:3)

## Partition and launch

**Split Exp5 by domain.** Each output retains its complete budget series, tabular comparison, slopes, and threshold crossings. Either domain can restart independently. The accepted names are `fulfillment_seed_7000` and `bottleneck_3d_seed_5000`.

**Keep Exp7 together with 33 workers.** Splitting by `--envs` lets a fast environment leave its prefix phase earlier, but Exp6 still determines the sweep finish. One Exp7 invocation preserves the native cross-environment pass rates for each κ and fits on `jtl110cpu` alongside everything else.

Paste the following block **once on each allocated node**, using the same scientific Python environment on both. It selects the node’s assignment, pins Exp6 to one allowed CPU, propagates every child’s exit status, and gives each invocation a separate output directory, log, Matplotlib cache, and Linux writer lock. The working tree changed during inspection, including Exp5’s grid, so the launcher reads **the exact Git commit** into node-local scratch. Allow about **1.3 GiB** of temporary disk per node during extraction.

```sh
sh <<'SWEEP'
set -eu

root='/home/erzhu419/mine_code/Auditable Coarse-to-Fine Quotient Planning'
base="$root/retained_evidence/or_r1_upgrades_v1"
rev=df94526da6951658590be6369e34e46dd5d70ffa
src=$(mktemp -d /tmp/or-r1-df94526.XXXXXXXX)
git -C "$root" archive -o "$src/revision.tar" "$rev"
cd "$src"
tar -xf revision.tar
rm revision.tar

export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONPATH=.
export PYTHONHASHSEED=0

run_one() (
    out="$base/$1"; mod=$2; workers=$3; shift 3
    mkdir -p "$out"
    exec 9>>"$out/.writer.lock"
    flock -n 9 || { echo "Writer already active in $out" >&2; exit 1; }
    export MPLCONFIGDIR="$out/.mpl"
    mkdir -p "$MPLCONFIGDIR"

    set -- python3 -B -u -m "learned_portal_phase3.or_r1_upgrades.$mod" \
        --full --workers "$workers" --out-dir "$out" "$@"

    if [ "$mod" = exp6_pq_scale_crossover ]; then
        cpu=$(awk '/^Cpus_allowed_list:/ {n=split($2,a,/[-,]/); print a[n]}' /proc/self/status)
        set -- taskset -c "$cpu" "$@"
    fi

    exec /usr/bin/time -f 'elapsed_s=%e largest_process_RSS_KiB=%M exit=%x' \
        "$@" >>"$out/run.log" 2>&1
)

pids=''
start() {
    [ -z "${R1_ONLY:-}" ] || [ "$R1_ONLY" = "$1" ] || return 0
    run_one "$@" &
    pids="$pids $!"
}

host=$(uname -n)
case ${host%%.*} in
    jtl110cpu)
        start exp8_struct_row   exp8_struct_row_planner      8
        start exp5_3d           exp5_sample_scaling         12 --domains bottleneck_3d_seed_5000
        start exp7_all          exp7_nonoracle_calibration  33
        start exp5_fulfillment  exp5_sample_scaling         30 --domains fulfillment_seed_7000
        start coupled_lower     coupled_lower_bound         10
        start exp9_sioux_falls  exp9_sioux_falls_network     4 --seed-offset 0
        ;;
    jtl110cpu2)
        start exp6_timing       exp6_pq_scale_crossover      1 --seeds-per-scale 2
        ;;
    *) echo "Unexpected host $host" >&2; exit 1 ;;
esac

[ -n "$pids" ] || { echo "No matching subtask on $host" >&2; exit 1; }
rc=0
for pid in $pids; do wait "$pid" || rc=1; done
cd /
rm -rf "$src"
exit "$rc"
SWEEP
```

For a single retry, set `export R1_ONLY=exp5_3d` or another first-column `start` name, then paste the block on its assigned node. `unset R1_ONLY` restores the full assignment. I checked the POSIX shell syntax and dry-ran both host branches.

## Execution risks

- **Checkpoint hits still cost CPU.** Exp5 rebuilds and hashes the trajectory before reading `checkpoints_exp5/`. Exp7 reconstructs the trajectory bundle and verifies its digests before accepting `checkpoints_exp7/prefix__*.json` or `arm__*.json`. Leave resume enabled on a retry. Both modules support `--no-resume` / `--force-recompute`. Their final JSON and Markdown use fixed names, so sharing an output directory would overwrite summaries even for disjoint job grids. [Exp5 checkpoint loader](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/df94526/learned_portal_phase3/or_r1_upgrades/exp5_sample_scaling.py#L306) · [Exp7 checkpoint loader](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/df94526/learned_portal_phase3/or_r1_upgrades/exp7_nonoracle_calibration.py#L690)
- **Exp6 has the greatest timeout exposure.** Lower, Exp6, Exp8, and Exp9 write results after the complete invocation. A scheduler kill during the last 47³ query loses the earlier five Exp6 instances. Sparse LU fill, Krylov fallback, and the goal-dependent solves make individual queries variable. Keep other workloads off the timing node throughout. Its reported PQ and direct-LU MiB fields count selected factors. At 47³ the probe reported **167 and 230 MiB** for those fields while process RSS reached **3,061 MiB**. The launcher’s GNU `time` RSS is also a *single-process* high-water mark. A per-job cgroup `memory.peak` gives the aggregate for a worker pool. [Factor accounting](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/df94526/learned_portal_phase3/or_r1_upgrades/exp6_pq_scale_crossover.py#L114) · [Serial execution and final write](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/df94526/learned_portal_phase3/or_r1_upgrades/exp6_pq_scale_crossover.py#L1116)
- **For Exp5, simultaneous fits drive RAM.** The passive collector streams transitions into state arrays and sparse edge counts. Increasing `T` to five million principally increases sampling time. The 3D high-resolution arm has the larger edge-feature matrices and solver workspaces. Exp5 dispatches largest budgets first, so its expensive jobs overlap immediately. [Passive collector](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/df94526/learned_portal_phase3/kriging_green_certificates/basis_and_priors.py#L426) · [Exp5 dispatch order](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/df94526/learned_portal_phase3/or_r1_upgrades/exp5_sample_scaling.py#L494)
- **Read the completion gates precisely.** Exp7 and Exp8 exit on zero-slack oracle status. Inspect Exp7’s witness and goodness-of-fit rates separately. Fixed seeds support replay, while elapsed fields, output-file hashes containing timings, and Exp6 crossover estimates can vary between runs. At this commit the Exp6 Markdown calls `K*` a “strict overtake” even though the calculation includes a break-even tie. The coupled-lower expediting cap also has a documented subnormal edge case that can remove a sole positive goal exit. [Exp7 summary](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/df94526/learned_portal_phase3/or_r1_upgrades/exp7_nonoracle_calibration.py#L1095) · [Exp8 completion gate](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/df94526/learned_portal_phase3/or_r1_upgrades/exp8_struct_row_planner.py#L950) · [Commit-specific numerical findings](</home/erzhu419/mine_code/Auditable Coarse-to-Fine Quotient Planning/workflow/03_diagnosis/batch_012_or_r1_upgrades_build_and_smoke/04c_codex_final_pass.md:6>)