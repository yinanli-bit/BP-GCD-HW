#pragma once
#include "bplcgcd/multi_gcd.hpp"
#include <algorithm>

#include <limits>
#include <stdexcept>

// Adapted from model/stream.hpp for integer C64 & B128. Build only from offline matrices. No trial parameters or truth.
namespace integer_gcd {
using css::Bits;

using css::N;
constexpr int INF = 1<<28;
struct Input {
    std::array<Bits,2> hard,s;
    int rel[2][N];
    int unit,probes;
};
struct Basis {
    Bits free;
    // Logical G columns in increasing physical order, including the implicit unit.
    std::vector<Bits> g;
};
struct Rom {
    const multi::Codebook &source;
    Basis matrices[2][16];
    explicit Rom(const multi::Codebook &b) : source(b) {
        for (int a = 0; a < 2; ++a)
            for (int i = 0; i < 16; ++i) {
                Basis &m = matrices[a][i];
                for (int j = 0; j < b.base.n; ++j) {
                    int l = b.index[a][i][j];
                    if (l >= 0) {
                        m.free.set(j);
                        m.g.push_back(b.bank[a][i].generator[l]);
                    }
                }
            }
    }
};
struct Candidate {
    int cost;
    int id;
    bool operator<(const Candidate &other) const {
        return cost < other.cost || (cost == other.cost && id < other.id);
    }
};
// Ordered-cell reduction. Unique physical coordinates guarantee deterministic keys.
template <bool largest, int size> void insert(Candidate (&cells)[size], Candidate entry) {
    if (largest ? entry < cells[size - 1] : cells[size - 1] < entry)
        return;
    for (auto &v : cells)
        if (largest ? v < entry : entry < v)
            std::swap(v, entry);
}
struct Axis {
    Bits words[64];
    int ids[8], anchor;
};
struct Result {
    Axis sides[2];
    int best;
    css::Pair word;
    int pw[128];
    css::Pair get(int i) const {
        int x = (i == 1 ? 1 : ((i & 1) ? 0 : i / 2)), z = (i == 1 ? 1 : ((i & 1) ? i / 2 : 0));
        return {sides[0].words[x], sides[1].words[z]};
    }
};

inline void axis(const Rom &rom, const Input &in, int a, Axis &out) {
    const auto &book = rom.source;
    const auto &rho = in.rel[a];
    const Bits &hard = in.hard[a];
    int n = book.base.n;
    Bits v;
    auto &H = book.base.axes[a].H;
    for (int j = 0; j < int(H.size()); ++j)
        if (in.s[a][j] != bool((H[j] & hard).count() % 2))
            v ^= book.bank[a][0].transform[j];
    Candidate bases[8];
    for (auto &b : bases)
        b = {INF, -1};
    for (int id = 0; id < 16; id++) {
        int risk = 0;
        for (int j : book.bank[a][id].free)
            risk += std::max(0, 4*in.unit - rho[j]);
        insert<false>(bases, {risk, id});
    }
    int minimum = INF;
    for (int t = 0; t < 8; t++) {
        int id = out.ids[t] = bases[t].id;
        const Basis &m = rom.matrices[a][id];
        Candidate S[12], D[12];
        for (auto &x : S)
            x = {INF, -1};
        for (auto &x : D)
            x = {-INF, -1};
        Bits y = hard ^ v;
        int addr[N], offset = 0;
        for (int j = 0; j < n; j++)
            if (m.free[j]) {
                addr[j] = offset;
                if (v[j])
                    y ^= m.g[offset];
                insert<false>(S, {rho[j], j});
                offset++;
            }
        Bits g[12], affected;
        for (int l = 0; l < 12; l++) {
            g[l] = m.g[addr[S[l].id]];
            affected |= g[l];
        }
        affected &= ~m.free;
        for (int j = 0; j < n; j++)
            if (affected[j])
                insert<true>(D, {rho[j], j});
        for (int j = 0, h = 0; j < 12 && h < 3 && D[j].id >= 0; j++)
            if (g[0][D[j].id] || g[1][D[j].id] || g[2][D[j].id])
                std::swap(D[h++], D[j]);
        int col[12] = {}, rhs = 0;
        for (int d = 0; d < 12; d++) {
            int j = D[d].id;
            if (j < 0) {
                D[d].cost = 0;
                continue;
            }
            rhs |= int(hard[j] != y[j]) << d;
            for (int l = 0; l < 12; l++)
                col[l] |= int(g[l][j]) << d;
        }
        Candidate table[8];
        for (auto &x : table)
            x = {INF, 8};
        for (int h = 0; h < 8; h++) {
            int dest = 0;
            int cost = 0;
            for (int j = 0; j < 3; j++)
                if (h >> j & 1) {
                    dest ^= col[j];
                    cost += S[j].cost;
                }
            auto &slot = table[dest & 7];
            slot = std::min(slot, Candidate{cost, h});
        }
        for (int d = 0; d < 3; d++) {
            Candidate prev[8];
            std::copy_n(table, 8, prev);
            for (int j = 0; j < 8; j++) {
                auto alt = prev[j ^ (1 << d)];
                alt.cost += D[d].cost;
                table[j] = std::min(prev[j], alt);
            }
        }
        Candidate keep[8];
        int masks[8] = {};
        for (auto &x : keep)
            x = {INF, 128};
        for (int i = 0; i < in.probes; i++) {
            int mask = book.tails[i], diff = rhs;
            for (int j = 3; j < 12; j++)
                if (mask >> j & 1)
                    diff ^= col[j];
            mask |= table[diff & 7].id;
            for (int j = 0; j < 3; j++)
                if (mask >> j & 1)
                    diff ^= col[j];
            int cost = 0;
            for (int j = 0; j < 12; j++)
                if (mask >> j & 1)
                    cost += S[j].cost;
            for (int j = 0; j < 12; j++)
                if (diff >> j & 1)
                    cost += D[j].cost;
            if (Candidate{cost, i} < keep[i % 8]) {
                keep[i % 8] = {cost, i};
                masks[i % 8] = mask;
            }
        }
        // Bit-parallel equivalent of the 13-bit stream. Preserve physical loss order.
        for (int group = 0; group < 8; group++) {
            int pos = 8 * group + t;
            Bits &u = out.words[pos];
            u = y;
            for (int j = 0; j < 12; j++)
                if (masks[group] >> j & 1)
                    u ^= g[j];
            Bits diff = u ^ hard;
            int loss = 0;
            for (int j = 0; j < n; j++)
                if (diff[j])
                    loss += rho[j];
            if (loss < minimum) {
                minimum = loss;
                out.anchor = pos;
            }
        }
    }
    std::swap(out.words[0], out.words[out.anchor]);
}
inline void decode(const Rom &rom, const Input &in, Result &out) {
    for (int a = 0; a < 2; a++)
        axis(rom, in, a, out.sides[a]);
    Candidate best{INF, -1};
    for (int t = 0; t < 8; t++)
        for (int g = 0; g < 8; g++)
            for (int lane = 0; lane < 2; lane++) {
                int i = 2 * (8 * g + t) + lane;
                auto u = out.get(i);
                int pw = out.pw[i] = int((u.x | u.z).count());
                if (Candidate{pw, i} < best) {
                    best = {pw, i};
                    out.word = u;
                    out.best = i;
                }
            }
}
} // namespace integer_gcd
