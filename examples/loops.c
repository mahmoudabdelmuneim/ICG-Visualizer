int sum_until(int limit) {
    int total = 0;

    for (int i = 0; i < limit; i++) {
        if (i == 2) {
            continue;
        }
        total += i;
        if (total > 20) {
            break;
        }
    }

    return total;
}
