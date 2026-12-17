#pragma once
#include "bplcgcd/css_gcd.hpp"
extern "C" {
#include "bplcgcd/quantum_channel.h"
}
#include <algorithm>
#include <cstdio>
#include <cmath>
#include <memory>
#include <numeric>
#include <string>
#include <stdexcept>

namespace experiment {
using namespace css;
inline void require(bool ok, const char *reason)
{
    if (!ok)
        throw std::runtime_error(reason);
}
struct Setup {
    BinaryMatrix hx{}, hz{};
    QuantumCode code{};
    BitVector s{};
    QbpWorkspace bp{};
    ~Setup()
    {
        qbp_workspace_free(&bp);
        bit_vector_free(&s);
        quantum_code_free(&code);
        binary_matrix_free(&hx);
        binary_matrix_free(&hz);
    }
    void init(char **paths)
    {
        for (auto m : {&hx, &hz}) {
            FILE *fp = std::fopen(*paths++, "r");
            require(fp, "open");
            auto st = binary_matrix_load(fp, m);
            std::fclose(fp);
            require(st == GF2_OK, "matrix");
        }
        require(quantum_code_init(&code, &hx, &hz) == QUANTUM_OK && bit_vector_init(&s, hx.rows) == GF2_OK,
                "input");
        require(qbp_workspace_init(&bp, &code) == QUANTUM_OK, "BP init");
    }
};

// A k-bit syndrome-independent projection per axis, used only after scoring.
// Span of the opposite kernel modulo the measured stabilizer checks.
struct Diagnostics {
    const Bank &b;
    std::vector<Bits> masks[2];
    explicit Diagnostics(const Bank &bank) : b(bank)
    {
        for (int a = 0; a < 2; a++) {
            std::array<Bits, N> rows{};
            auto extend = [&](Bits w) {
                for (int j = 0; j < b.n; j++)
                    if (w[j]) {
                        if (rows[j].none()) {
                            rows[j] = w;
                            return true;
                        }
                        w ^= rows[j];
                    }
                return false;
            };
            for (auto &h : b.axes[a].H)
                extend(h);
            for (auto &g : b.axes[1 - a].bank[0].generator)
                if (extend(g))
                    masks[a].push_back(g);
            require(masks[a].size() ==
                        b.n - b.axes[0].bank[0].pivot.size() - b.axes[1].bank[0].pivot.size(),
                    "logical dimension");
        }
    }
    bool correct(const Pair &w, const Pair &err) const
    {
        auto dx = w.x ^ err.x, dz = w.z ^ err.z;
        for (auto &h : masks[0])
            if ((dx & h).count() % 2)
                return false;
        for (auto &h : masks[1])
            if ((dz & h).count() % 2)
                return false;
        return true;
    }
};

}
