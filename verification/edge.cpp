#include "css_experiment.hpp"
#include "stream.hpp"
#include <cmath>
#include <cstdlib>
using namespace experiment;
static bool active;
static unsigned bad;
#ifdef WATCH
extern "C" {
void *__real_malloc(size_t);
void *__real_calloc(size_t, size_t);
void *__real_realloc(void *, size_t);
void *__real__Znwm(size_t);
void *__real__Znam(size_t);
Gf2Status __real_binary_matrix_systematize(const BinaryMatrix *, BinarySystematic *);
void *__wrap_malloc(size_t n) {
    bad += active;
    return __real_malloc(n);
}
void *__wrap_calloc(size_t n, size_t w) {
    bad += active;
    return __real_calloc(n, w);
}
void *__wrap_realloc(void *v, size_t n) {
    bad += active;
    return __real_realloc(v, n);
}
void *__wrap__Znwm(size_t n) {
    bad += active;
    return __real__Znwm(n);
}
void *__wrap__Znam(size_t n) {
    bad += active;
    return __real__Znam(n);
}
Gf2Status __wrap_binary_matrix_systematize(const BinaryMatrix *m, BinarySystematic *b) {
    bad += active;
    return __real_binary_matrix_systematize(m, b);
}
}
#endif
int main(int argc, char **argv) {
    require(argc == 3, "edge hx hz");
    Setup e;
    e.init(argv + 1);
    Bank bank(e.code);
    multi::Codebook b(bank, multi::Design::Complement);
    const stream::Rom rom(b);
    std::vector<double> v(bank.n, 0);
    QbpResult post{};
    post.length = bank.n;
    post.post_x = post.post_y = post.post_z = v.data();
    Input in(bank, post, e.s);
    multi::Output ref;
    stream::Result got;
    multi::Plan plan{16,    8, 64, 12, 128, multi::Rule::Risk, multi::Mode::Join, true, false,
                     false, 8, 0,  0,  true};
    for (int test = 0; test < 6; test++) {
        for (int a = 0; a < 2; a++) {
            for (int j = 0; j < bank.n; j++) {
                in.hard[a][j] = (test + j + a) % 3 == 0;
                in.rel[a][j] = test == 0   ? 0.
                               : test == 1 ? 4.
                               : test == 2 ? 3.9999999999999996
                               : test == 3 ? std::nextafter(4., 5.)
                                           : double((j * 7 + a) % test);
            }
            for (int j = 0; j < int(bank.axes[a].H.size()); j++)
                in.s[a][j] = (j + a) % 2 == 0;
        }
        multi::search(b, in, plan, ref);
        active = true;
        stream::decode(rom, in, got);
        active = false;
        require(!bad && got.best == ref.list.best, "guard or first minimum");
        if (test == 0)
            for (auto &side : got.sides) {
                require(side.anchor == 0, "first anchor");
                for (int i = 0; i < 8; i++)
                    require(side.ids[i] == i, "risk tie");
            }
        for (int i = 0; i < 128; i++) {
            auto word = got.get(i);
            auto &gold = ref.list.items[i];
            require(word.x == gold.word.x && word.z == gold.word.z && got.pw[i] == gold.weight,
                    "ordered candidate");
        }
    }
    std::printf("edge n=%d tests=6 words=768 guarded_calls=%u PASS\n", bank.n, bad);
}
