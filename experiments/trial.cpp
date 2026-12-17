#include "css_experiment.hpp"
#include "stream.hpp"
#include <cstdint>
#include <fstream>
using namespace experiment;
using namespace multi;
namespace {
// Test harness only. CSV has one BP record per frame plus one per method on triggers.
using U = std::uint64_t;
struct Hash {
    U v = 14695981039346656037ULL;
    void add(U x) { v = (v ^ x) * 1099511628211ULL; }
    void add(const Bits &x) { add(std::hash<Bits>{}(x)); }
    void add(const Pair &p) {
        add(p.x);
        add(p.z);
    }
};
void record(int frame, const char *name, const List &l, const Diagnostics &d, const Pair &err,
            int iter) {
    int hit = 0, minpw = 999, dup = 0;
    Hash h;
    int slots[512] = {};
    for (int i = 0; i < l.count; i++) {
        auto &e = l.items[i];
        if (d.correct(e.word, err)) {
            if (!hit)
                hit = i + 1;
            minpw = std::min(minpw, e.weight);
        }
        h.add(e.word);

        Hash keyhash;
        keyhash.add(e.word);
        int key = keyhash.v % 512;
        while (slots[key]) {
            auto &w = l.items[slots[key] - 1].word;
            if (w.x == e.word.x && w.z == e.word.z) {
                dup++;
                break;
            }
            key = (key + 1) % 512;
        }
        slots[key] = i + 1;
    }
    const auto &best = l.items[l.best];
    std::printf("%d,%s,%d,%d,%d,%d,%d,%d,%d,%d,%lx\n", frame, name, !d.correct(best.word, err), iter,
                hit, l.best + 1, best.weight, hit ? minpw : -1, dup, l.count, (unsigned long)h.v);
}
void trial(char **argv) {
    Setup e;
    e.init(argv + 1);
    double p = std::stod(argv[3]);
    int start = std::stoi(argv[4]), length = std::stoi(argv[5]), seed = std::stoi(argv[6]);
    struct Arm {
        std::string name;
        Plan p;
    };
    std::vector<Arm> arms;
    std::ifstream file(argv[7]);
    Arm arm;
    int design, rule, mode;
    auto &cfg = arm.p;
    while (file >> arm.name) {
        require(bool(file >> design >> cfg.stored >> cfg.active >> cfg.probes >> cfg.delta >>
                     cfg.limit >> rule >> mode >> cfg.touched >> cfg.cross >> cfg.gate >> cfg.groups >>
                     cfg.feedback >> cfg.bias >> cfg.steer) &&
                    design == 4,
                "plan");
        cfg.select = Rule(rule);
        cfg.mode = Mode(mode);
        arms.push_back(arm);
    }
    require(!arms.empty() && arms.front().name == "C64", "missing C64");
    Bank bank(e.code);
    Codebook book(bank, Design::Complement);
    stream::Rom rom(book);
    Diagnostics diag(bank);
    PauliProbabilities prob{};
    double prior[3];
    require(quantum_depolarizing_probabilities(p, &prob) == QUANTUM_OK &&
                quantum_prior_llr(&prob, prior) == QUANTUM_OK,
            "prior");
    std::vector<double> x(bank.n, prior[0]);
    QbpPrior in{size_t(bank.n), x.data(), x.data(), x.data()};
    QbpConfig bp{};
    bp.max_iterations = 8;
    bp.nms_scale = .625;
    std::vector<Pauli> physical(bank.n);
    double peak[4] = {};
    for (int f = start; f < start + length; f++) {
        QbpResult post{};
        require(quantum_depolarizing_sample(p, seed, f, bank.n, physical.data()) == QUANTUM_OK &&
                    quantum_code_syndrome(&e.code, physical.data(), bank.n, &e.s) == QUANTUM_OK &&
                    qbp_decode(&e.bp, &bp, &in, &e.s, &post) == QUANTUM_OK,
                "BP");
        Pair err = bank.pack(physical.data());
        Hash h;
        h.add(err);
        for (size_t j = 0; j < e.s.length; j++)
            h.add(e.s.data[j]);
        for (auto row : {post.post_x, post.post_y, post.post_z})
            for (int j = 0; j < bank.n; j++) {
                h.add(std::hash<double>{}(row[j]));
                peak[0] = std::max(peak[0], std::abs(row[j]));
            }
        bool direct = post.syndrome_matched && !diag.correct(bank.pack(post.hard_estimate), err);
        int iter = int(post.iterations_used);
        std::printf("%d,BP,%d,%d,%d,0,0,0,0,0,%lx\n", f, direct, iter, !post.syndrome_matched,
                    (unsigned long)h.v);
        if (post.syndrome_matched)
            continue;
        Input input(bank, post, e.s);
        for (int a = 0; a < 2; a++) {
            double sum = 0;
            for (int j = 0; j < bank.n; j++) {
                peak[1] = std::max(peak[1], input.rel[a][j]);
                sum += input.rel[a][j];
            }
            peak[2] = std::max(peak[2], sum);
            for (auto &base : book.bank[a]) {
                double risk = 0;
                for (int j : base.free)
                    risk += std::max(0., 4 - input.rel[a][j]);
                peak[3] = std::max(peak[3], risk);
            }
        }
        List l;
        css::search(bank, input, {128, 16, 8, 12, 256, Order::Soft, Score::Prior, true}, l);
        record(f, "CorePW", l, diag, err, iter);
        for (auto &a : arms) {
            Output out;
            multi::search(book, input, a.p, out);
            record(f, a.name.c_str(), out.list, diag, err, iter);
            if (a.name != "C64")
                continue;
            stream::Result hw;
            stream::decode(rom, input, hw);
            require(hw.best == out.list.best && out.list.count == 128, "winner");
            l.count = 128;
            l.best = hw.best;
            for (int j = 0; j < 128; j++) {
                auto cand = hw.get(j);
                auto &ref = out.list.items[j];
                require(ref.word.x == cand.x && ref.word.z == cand.z && hw.pw[j] == ref.weight,
                        "word or PW");
                l.items[j] = {cand, hw.pw[j], 0};
            }
            require(hw.word.x == l.items[l.best].word.x && hw.word.z == l.items[l.best].word.z,
                    "recovery");
            // Every component appears in a star pair. Check each once via independent
            // parity of the supplied H rows (not a search condition).
            for (int axis = 0; axis < 2; axis++)
                for (auto &word : hw.sides[axis].words) {
                    int j = 0;
                    for (auto &row : bank.axes[axis].H)
                        require(((row & word).count() & 1) == input.s[axis][j++], "syndrome");
                }
            record(f, "Stream", l, diag, err, iter);
        }
    }
    std::fprintf(stderr, "%.17g %.17g %.17g %.17g\n", peak[0], peak[1], peak[2], peak[3]);
}
} // namespace
int main(int argc, char **argv) {
    try {
        require(argc == 9, "hx hz p start count seed plan 0");
        trial(argv);
        return std::ferror(stdout) ? 2 : 0;
    } catch (const std::exception &ex) {
        std::fprintf(stderr, "%s\n", ex.what());
        return 1;
    }
}
