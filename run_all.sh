#!/usr/bin/env bash
# Reproduces every run. Two workers. Each line: name reps start world options
set -e
cd "$(dirname "$0")"
[ -f data/world.parquet ]      || python3 src/prep.py 0.015 300000
[ -f data/world_p003.parquet ] || python3 src/prep.py 0.003 300000 _p003
[ -f data/world_p035.parquet ] || python3 src/prep.py 0.035 300000 _p035
R='"treats":["aa","edge_filter","midbin_filter","report_removal"]'
jobs() {
  for s in 0 70 140 270; do n=$([ $s -lt 140 ] && echo 70 || echo 130); echo "primary $n $s world {}"; done
  for s in 0 100; do
    echo "taste0 100 $s world {$R,\"taste_sigma\":0}"
    echo "taste025 100 $s world {$R,\"taste_sigma\":0.25}"
    echo "taste1 100 $s world {$R,\"taste_sigma\":1.0}"
    echo "prev003 100 $s world_p003 {$R}"
    echo "prev035 100 $s world_p035 {$R}"
    echo "bins100 100 $s world {$R,\"bins\":\"eq100\"}"
    echo "binsq10 100 $s world {$R,\"bins\":\"q10\"}"
    echo "cal50k 100 $s world {$R,\"calibration_labels\":50000}"
    echo "majority 100 $s world {$R,\"majority\":true}"
    echo "days28 100 $s world {$R,\"days\":28}"
    echo "small 100 $s world {\"treats\":[\"aa\",\"report_removal:0.07\",\"report_removal:0.03\",\"demotion:0.035\",\"demotion:0.014\"]}"
  done
}
jobs | while read name n s world opts; do
  f=$(printf "results/runs/%s_%04d.parquet" "$name" "$s")
  [ -f "$f" ] || printf '%s\t%s\t%s\t%s\t%s\n' "$name" "$n" "$s" "$world" "$opts"
done | xargs -P 2 -d '\n' -I{} bash -c 'IFS=$'"'"'\t'"'"' read -r a b c d e <<< "{}"; python3 src/sim.py "$a" "$b" "$c" "$d" "$e" | tail -1'
python3 src/analyze.py > results/analyze.log
