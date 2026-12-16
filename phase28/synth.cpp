// Search compositions of affine update, boundary transform and an output guard.
// A guard is an interval of thresholds, intersected as edges become evaluable.
#include <algorithm>
#include <array>
#include <cmath>
#include <vector>
#include <queue>
#include <tuple>
using namespace std;

constexpr int MAXOPS = 36;
struct Range {
    int lo[2], hi[2];
    bool add(int z, int y, int g) {
        if (y) lo[g] = max(lo[g], z + 1);
        else hi[g] = min(hi[g], z);
        return lo[g] <= hi[g];
    }
    bool intersect(const Range& other) {
        for (int i = 0; i < 2; i++) {
            lo[i] = max(lo[i], other.lo[i]);
            hi[i] = min(hi[i], other.hi[i]);
            if (lo[i] > hi[i]) return false;
        }
        return true;
    }
};

using Row = array<int, 14>; // cost, shape, bound, initial, k0, k1, (slope, intercept) * 4
struct Op { int m, b, cost; };
struct Fit {
    int parent[101]{}, act[101]{}, y[101]{};
    vector<int> pure[4];
    int count = 0, mask[101]{}, state[101]{};
    int n = 0, shape = 0, reg = 0, order[4] = {0, 1, 2, 3};
    int op[4]{}, table[MAXOPS][50]{};
    Range ranges[4][MAXOPS]{};
    vector<Op> ops;
    vector<int> possible[4], check[4];
    long long total = 0, matches = 0, cut = 0;
    int used = 0, budget = 0, keep = 0;
    priority_queue<Row> top;

    void init_ops() {
        ops.clear();
        ops.push_back({1, 0, 0});
        ops.push_back({0, 0, 1}); ops.push_back({0, n - 1, 1});
        for (int d = 1; d <= 8; d++)
            for (int s : {1, -1}) ops.push_back({1, d * s, 1 + int(log2(d))});
        for (int m : {2, -1, 3})
            for (int b : {0, 1, -1}) ops.push_back({m, b, 3 + (b != 0) + (m == 3)});
        for (int j = 0; j < int(ops.size()); j++)
        for (int s = 0; s < n; s++) {
            int v = ops[j].m * s + ops[j].b;
            if (shape == 0) v = (v % n + n) % n;
            if (shape == 1 || shape == 3) v = clamp(v, 0, n - 1);
            if (shape == 2) {int p = 2 * n - 2; v = (v % p + p) % p; v = min(v, p - v);}
            table[j][s] = v;
        }
    }

    void emit(Range r) {
        int lo = max(r.lo[0], r.lo[1]), hi = min(r.hi[0], r.hi[1]);
        if (shape == 3 && lo <= hi) return; // simpler guard already expresses the data
        int cost = 4 + int(log2(n)) + int(log2(reg + 1)) + 2 * (shape == 2) + 4 * (shape == 3);
        Row row = {0, shape, n, reg};
        for (int a = 0; a < 4; a++) {
            Op o = ops[op[a]];
            cost += o.cost;
            row[6 + 2 * a] = o.m;
            row[7 + 2 * a] = o.b;
        }
        for (int k = r.lo[0]; k <= r.hi[0]; k++) {
            int lower = shape == 3 ? r.lo[1] : k, upper = shape == 3 ? r.hi[1] : k;
            for (int j = lower; j <= upper; j++) {
                row[0] = cost + int(log2(k)) + int(log2(1 + abs(k - j)));
                row[4] = k;
                row[5] = j;
                ++matches;
                if (int(top.size()) < keep) top.push(row);
                else if (row < top.top()) {top.pop(); top.push(row);}
            }
        }
    }
    void dfs(int d, Range r) {
        int a = order[d];
        for (int o : possible[a]) {
            if (++used > budget) return;
            Range q = r;
            if (!q.intersect(ranges[a][o])) continue;
            op[a] = o;
            bool good = true;
            for (int i : check[d]) {
                state[i] = table[op[act[i]]][state[parent[i]]];
                if (!q.add(state[i], y[i], shape == 3 ? y[parent[i]] : 0)) {good = false; break;}
            }
            if (!good) continue;
            if (d == 3) emit(q); else dfs(d + 1, q);
        }
    }
    // Constrain each action on pure paths, then assign the most constrained first.
    void solve_bound() {
        init_ops();
        for (reg = 0; reg < n; reg++) {
            Range start = {{1, 1}, {n - 1, n - 1}};
            if (!start.add(reg, y[0], 0)) continue;
            bool ok = true;
            for (int a = 0; a < 4; a++) {
                possible[a].clear();
                for (int o = 0; o < int(ops.size()); o++) {
                    if (shape == 3 && o >= 19) break;
                    Range r = start;
                    int x = reg;
                    bool valid = true;
                    for (int i : pure[a]) {
                        x = table[o][x];
                        if (!r.add(x, y[i], shape == 3 ? y[parent[i]] : 0)) {valid = false; break;}
                    }
                    if (valid) {ranges[a][o] = r; possible[a].push_back(o);}
                }
                if (possible[a].empty()) {ok = false; break;}
            }
            if (!ok) continue;
            sort(order, order + 4, [&](int a, int b) {return make_pair(possible[a].size(), a) < make_pair(possible[b].size(), b);});
            // Visit each mixed edge when the last operation in its path is assigned.
            for (auto &v : check) v.clear();
            int rank[4];
            for (int i = 0; i < 4; i++) rank[order[i]] = i;
            for (int i = 1; i <= count; i++) {
                int d = 0;
                for (int a = 0; a < 4; a++) if (mask[i] & (1 << a)) d = max(d, rank[a]);
                check[d].push_back(i);
            }
            state[0] = reg;
            dfs(0, start);
            if (used >= budget) {++cut; return;}
        }
    }
};
extern "C" int synth(int m, const int* e, int init, int cap, int *out, long long *stats) {
    if (!e || !out || !stats || m < 1 || m > 100 || init < 0 || init > 1 || cap <= 0 || cap > 1000) return -1;
    Fit f;
    f.y[0] = init;
    f.keep = cap;
    for (int i = 1; i <= m; i++) {
        int p = e[3 * i - 3], a = e[3 * i - 2], y = e[3 * i - 1];
        if (p < 0 || p >= i || a < 0 || a >= 4 || y < 0 || y > 1) return -1;
        f.parent[i] = p;
        f.act[i] = a;
        f.y[i] = y;
        f.mask[i] = f.mask[p] | (1 << a);
        if (f.mask[i] == (1 << a)) f.pure[a].push_back(i);
    }
    f.count = m;
    int count = 0;
    for (f.shape = 0; f.shape < 4; f.shape++) {
        for (f.n = 2; f.n <= 44; f.n++) {
            f.used = 0;
            f.budget = 14000;
            f.solve_bound();
            f.total += f.used;
        }
        int base = count;
        count += int(f.top.size());
        for (int i = count - 1; i >= base; i--) {
            auto row = f.top.top();
            f.top.pop();
            copy(row.begin(), row.end(), out + 14 * i);
        }
    }
    stats[0] = f.total;
    stats[1] = f.matches;
    stats[2] = f.cut;
    return count;
}

// Compose an independent mode bit with a conditional increment. An action can
// observe the register without mutating it. Learn read threshold as an interval.
extern "C" int guards(int m, const int* e, int *out, int cap) {
    if (!e || !out || m < 1 || m > 100 || cap <= 0) return -1;
    for (int i = 0; i < m; i++) if (e[3 * i] < 0 || e[3 * i] > i || e[3 * i + 1] < 0 || e[3 * i + 1] >= 4) return -1;
    int cnt = 0;
    array<int, 4> a = {0, 1, 2, 3};
    do {
        int op[4];
        for (int b = 0; b < 4; b++) op[a[b]] = b;
        bool can = true;
        for (int i = 0; i < m; i++) if (e[3 * i + 2] && op[e[3 * i + 1]] != 0) can = false;
        if (!can) continue;
        constexpr int p = 1, clear = 1;
        for (int n = 2; n <= 44; n++)
        for (int q = 2; q <= 8; q++)
        for (int mode = 0; mode < 2; mode++)
        for (int initial = 0; initial < n; initial++) {
            if (p >= n || q >= n || p == q) continue;
            int x[101] = {}, b[101] = {}, lo = 1, hi = n - 1; x[0] = initial;
            for (int i = 1; i <= m && lo <= hi; i++) {
                int j = e[3 * i - 3], u = op[e[3 * i - 2]], y = e[3 * i - 1];
                x[i] = x[j];
                b[i] = b[j];
                if (u == 0) {if (y) lo = max(lo, x[i] + 1); else hi = min(hi, x[i]);}
                if (u == 1) x[i] = (x[j] + (b[j] ? q : p)) % n;
                if (u == 2) b[i] = mode ? 1 : 1 - b[j];
                if (u == 3) {x[i] = 0; if (clear) b[i] = 0;}
            }
            for (int k = lo; k <= hi; k++) {
                if (cnt == cap) return cnt;
                int row[] = {n, k, p, q, mode, clear, initial, op[0], op[1], op[2], op[3]};
                copy(row, row + 11, out + cnt++ * 11);
            }
        }
    } while (next_permutation(a.begin(), a.end()));
    return cnt;
}
