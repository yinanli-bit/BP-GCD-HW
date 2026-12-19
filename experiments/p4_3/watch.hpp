#include "css_experiment.hpp"
#include "bplcgcd/multi_gcd.hpp"
#include <cfenv>
#include <cstdint>
#include <cstdlib>
#include <tuple>
using namespace experiment;
using namespace multi;
namespace {
bool online;
unsigned allocations, ge;
}
extern "C" {
void *__real_malloc(size_t);
void *__real_calloc(size_t, size_t);
void *__real_realloc(void *, size_t);
void *__real__Znwm(size_t);
void *__real__Znam(size_t);
Gf2Status __real_binary_matrix_systematize(const BinaryMatrix *, BinarySystematic *);
void *__wrap_malloc(size_t n) { allocations += online; return __real_malloc(n); }
void *__wrap_calloc(size_t n, size_t w) { allocations += online; return __real_calloc(n,w); }
void *__wrap_realloc(void *p, size_t n) { allocations += online; return __real_realloc(p,n); }
void *__wrap__Znwm(size_t n) { allocations += online; return __real__Znwm(n); }
void *__wrap__Znam(size_t n) { allocations += online; return __real__Znam(n); }
Gf2Status __wrap_binary_matrix_systematize(const BinaryMatrix *m, BinarySystematic *b) {
    ge += online;
    return __real_binary_matrix_systematize(m,b);
}
}
