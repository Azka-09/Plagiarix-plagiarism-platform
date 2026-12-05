#include <stdio.h>

/* prime helpers */
int check(int value)
{
    if (value < 2)
        return 0;
    for (int d = 2; d * d <= value; d++)
    {
        if (value % d == 0)
            return 0;
    }
    return 1;
}

int tally(int upto)
{
    int total = 0;
    for (int x = 2; x <= upto; x++)
    {
        if (check(x))
            total++;
    }
    return total;
}

int main(void)
{
    printf("%d\n", tally(100));
    return 0;
}
