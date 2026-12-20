using System;

outer:
for (int i = 0; i < 2; i++) {
    for (int j = 0; j < 2; j++) {
        Console.WriteLine(i + "," + j);
        continue outer;
    }
}
Console.WriteLine("Done");
