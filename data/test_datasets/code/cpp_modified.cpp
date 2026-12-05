#include <vector>

int findIndex(const std::vector<int>& values, int key) {
    int left = 0;
    int right = static_cast<int>(values.size()) - 1;
    while (left <= right) {
        int centre = left + (right - left) / 2;
        if (values[centre] == key)
            return centre;
        if (values[centre] < key)
            left = centre + 1;
        else
            right = centre - 1;
    }
    return -1;
}
