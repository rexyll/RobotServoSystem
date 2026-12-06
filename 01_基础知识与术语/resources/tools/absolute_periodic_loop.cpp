// Reference skeleton: absolute periodic wait on CLOCK_MONOTONIC.
// Educational timing loop only; NOT a safety-rated servo controller.
#include <cerrno>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <ctime>
#include <limits>

static int64_t to_ns(const timespec& t) {
    return static_cast<int64_t>(t.tv_sec) * 1000000000LL + t.tv_nsec;
}

static timespec from_ns(int64_t ns) {
    timespec t{};
    t.tv_sec = static_cast<time_t>(ns / 1000000000LL);
    t.tv_nsec = static_cast<long>(ns % 1000000000LL);
    if (t.tv_nsec < 0) { --t.tv_sec; t.tv_nsec += 1000000000L; }
    return t;
}

static int sleep_until_monotonic(int64_t target_ns) {
    const timespec target = from_ns(target_ns);
    for (;;) {
        const int rc = clock_nanosleep(CLOCK_MONOTONIC, TIMER_ABSTIME, &target, nullptr);
        if (rc == 0) return 0;
        if (rc == EINTR) continue; // retry the SAME absolute deadline
        return rc;                 // clock_nanosleep returns an error number
    }
}

int main(int argc, char** argv) {
    const int64_t period_ns = (argc > 1) ? std::strtoll(argv[1], nullptr, 10) : 1000000LL;
    const int64_t cycles = (argc > 2) ? std::strtoll(argv[2], nullptr, 10) : 10000LL;
    if (period_ns <= 0 || cycles <= 0 ||
        cycles > std::numeric_limits<int64_t>::max() - 2 ||
        period_ns > std::numeric_limits<int64_t>::max() / (cycles + 2)) {
        std::fprintf(stderr, "invalid period/cycle count\n");
        return EXIT_FAILURE;
    }

    timespec now_ts{};
    if (clock_gettime(CLOCK_MONOTONIC, &now_ts) != 0) {
        std::perror("clock_gettime");
        return EXIT_FAILURE;
    }

    // First release is one period after initialization; use a shared epoch
    // and explicit phase offsets when coordinating multiple periodic tasks.
    const int64_t epoch_ns = to_ns(now_ts);
    int64_t release_ns = epoch_ns + period_ns;
    int64_t missed_total = 0;
    int64_t max_lateness_ns = 0;

    for (int64_t i = 0; i < cycles; ++i) {
        const int rc = sleep_until_monotonic(release_ns);
        if (rc != 0) {
            std::fprintf(stderr, "clock_nanosleep failed: %d\n", rc);
            return EXIT_FAILURE;
        }

        if (clock_gettime(CLOCK_MONOTONIC, &now_ts) != 0) {
            std::perror("clock_gettime");
            return EXIT_FAILURE;
        }
        const int64_t wake_ns = to_ns(now_ts);
        const int64_t lateness_ns = wake_ns - release_ns;
        if (lateness_ns > max_lateness_ns) max_lateness_ns = lateness_ns;

        // Replace this section with bounded, non-blocking control work.
        // Measure execution time and pass actual dt to stateful algorithms.

        release_ns += period_ns; // preserve original phase; do not use wake+period

        // Skip expired releases rather than executing an uncontrolled catch-up burst.
        // A real servo must select this policy only after controller/safety analysis.
        if (clock_gettime(CLOCK_MONOTONIC, &now_ts) != 0) {
            std::perror("clock_gettime");
            return EXIT_FAILURE;
        }
        const int64_t after_work_ns = to_ns(now_ts);
        while (release_ns <= after_work_ns) {
            release_ns += period_ns;
            ++missed_total;
        }
    }

    std::printf("missed_releases=%lld max_wake_lateness_ns=%lld\n",
                static_cast<long long>(missed_total),
                static_cast<long long>(max_lateness_ns));
    return EXIT_SUCCESS;
}
