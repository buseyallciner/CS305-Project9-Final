outer:
for (let i = 0; i < 2; i++) {
    for (let j = 0; j < 2; j++) {
        console.log(i + "," + j);
        break outer;
    }
}
console.log("Done");
