
#include <iostream>
using namespace std;

int main() {
    cout << "Start" << endl;

    goto finish;

    cout << "This line is skipped" << endl;

finish:
    cout << "End" << endl;

    return 0;
}

