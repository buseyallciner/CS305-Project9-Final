
#include <iostream>
using namespace std;

int main() {
    int number = 1;

    switch (number) {
        case 1:
            cout << "Case 1" << endl;
            [[fallthrough]];

        case 2:
            cout << "Case 2" << endl;
            break;

        default:
            cout << "Default" << endl;
    }

    return 0;
}

