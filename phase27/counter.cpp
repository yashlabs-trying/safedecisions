// Bounded, per-call search over integer register programs. No global learner state.
#include <algorithm>
#include <array>
#include <vector>

namespace {
constexpr int actions = 4, stride = 17, max_bound = 48, max_edges = 100;
constexpr int codes = 19; // increments -8..8 followed by reset-low and reset-high
constexpr int max_tries = 450000;
enum Mode { Pulse, Window, Floor };

struct Search {
    int count;
    const int* edges; // (earlier node, action, bit), root is node zero
    int* out;
    int limit;
    int tries = 0, size = 0;
    int mode = 0, n = 0, k = 0, initial = 0;
    std::array<int, actions> op{};
    int next[codes][max_bound + 1]{}, bit[codes][max_bound + 1]{};
    std::vector<int> choices[actions]{};

    bool full() const { return size >= limit || tries >= max_tries; }

    // Ignore paths passing through an action with no assigned rule yet.
    bool consistent(int depth) const {
        int states[max_edges + 1];
        states[0] = initial;
        for (int i = 0; i < count; ++i) {
            const int* e = edges + 3 * i;
            int a = e[1], x = states[e[0]];
            if (a >= depth || x < 0) {
                states[i + 1] = -1;
                continue;
            }
            int code = op[a] + 8;
            if (bit[code][x] != e[2]) return false;
            states[i + 1] = next[code][x];
        }
        return true;
    }

    void assign(int a) {
        if (a == actions) {
            int* row = out + 8 * size++;
            row[0] = mode;
            row[1] = n;
            row[2] = k;
            row[3] = initial;
            std::copy(op.begin(), op.end(), row + 4);
            return;
        }
        for (int delta : choices[a]) {
            op[a] = delta;
            ++tries;
            if (consistent(a + 1)) assign(a + 1);
            if (full()) return;
        }
    }

    void search(const int* signature) {
        int top = mode == Floor ? n : n - 1;
        int unary[codes][max_bound + 1];
        for (int c = 0; c < codes; ++c) {
            for (int x = 0; x <= top; ++x) {
                int z = c == 17 ? 0 : c == 18 ? top : x + c - 8;
                int t = mode == Pulse ? std::max(0, z) % n :
                        mode == Window ? (z % n + n) % n : std::clamp(z, 0, n);
                next[c][x] = t;
                bit[c][x] = mode == Pulse ? z >= n : mode == Window ? t < k : t == 0;
            }
            for (int x = 0; x <= top; ++x) {
                int s = x, b = 0;
                for (int j = 0; j < stride; ++j) {
                    b = b * 2 + bit[c][s];
                    s = next[c][s];
                }
                unary[c][x] = b;
            }
        }
        for (initial = 0; initial <= top && !full(); ++initial) {
            int a = 0;
            for (; a < actions; ++a) {
                choices[a].clear();
                for (int c = 0; c < codes; ++c)
                    if (unary[c][initial] == signature[a]) choices[a].push_back(c - 8);
                if (choices[a].empty()) break;
            }
            if (a == actions) assign(0);
        }
    }
};
} // namespace

extern "C" int fit(int count, const int* edges, int* out, int limit, int* diag) {
    if (count < stride * actions || count > max_edges || limit <= 0 ||
        !edges || !out || !diag) return -1;
    int last[actions]{}, len[actions]{}, bits[actions]{};
    for (int i = 0; i < count; ++i) {
        int p = edges[3*i], a = edges[3*i+1], y = edges[3*i+2];
        if (p < 0 || p > i || a < 0 || a >= actions || (y != 0 && y != 1)) return -1;
        if (last[a] == p && len[a] < 20) {
            last[a] = i + 1;
            ++len[a];
            bits[a] = bits[a] * 2 + y;
        }
    }
    bool informative = false;
    for (int a = 0; a < actions; ++a) {
        if (len[a] < stride) return -1;
        if (bits[a] && bits[a] != (1 << len[a]) - 1) informative = true;
        bits[a] >>= len[a] - stride;
    }
    diag[0] = diag[1] = 0;
    if (!informative) return 0;
    Search s{count, edges, out, limit};
    for (s.n = 2; s.n <= max_bound && !s.full(); ++s.n)
        for (s.mode = Pulse; s.mode <= Floor && !s.full(); ++s.mode)
            for (s.k = 1; s.k <= (s.mode == Window ? s.n - 1 : 1) && !s.full(); ++s.k)
                s.search(bits);
    diag[0] = s.tries;
    diag[1] = s.full();
    return s.size;
}
