using System;

int number = 1;
switch (number)
{
    case 1:
        Console.WriteLine("Case 1");
        goto case 2;
    case 2:
        Console.WriteLine("Case 2");
        goto default;
    default:
        Console.WriteLine("Default");
        break;
}
