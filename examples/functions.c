double scale(double value, int factor) {
    return value * factor;
}

int main(void) {
    double result = scale(2.5, 4);
    return result >= 10.0;
}
