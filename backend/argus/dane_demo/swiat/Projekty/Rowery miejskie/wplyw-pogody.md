# Wpływ pogody na popyt na rowery

Osobna analiza, bo pogoda okazała się najsilniejszą cechą zewnętrzną. Wszystkie wartości liczę z godzin, dla których dostępne były zarówno dane o wypożyczeniach, jak i pomiary pogodowe.

## Deszcz

Porównałam popyt w godzinach z opadem powyżej 1 mm z godzinami suchymi o tej samej porze i w ten sam dzień tygodnia. Spadek jest ogromny: średnio 62% mniej wypożyczeń. Przy mżawce (0,1 do 1 mm) spadek to tylko 18%, więc ludzie nie rezygnują z roweru przy lekkim deszczu.

## Temperatura

Zależność jest nieliniowa. Optimum popytu to 22 do 26 stopni. Poniżej 5 stopni popyt jest o połowę mniejszy niż przy 15 stopniach, a powyżej 32 stopni także spada, o około 14%, bo w upał ludzie unikają wysiłku w środku dnia i przesuwają jazdę na wieczór.

## Wiatr

Wiatr poniżej 6 m/s nie ma wpływu. Powyżej 9 m/s popyt spada o około 21%. Wrocław jest płaski, więc nie ma wzniesień, które tłumaczyłyby niechęć, ale porywy wiatru na mostach i nad Odrą są nieprzyjemne.

## Efekt opóźniony

Zaskoczyło mnie, że po dniu z ulewą popyt w następnym dniu też jest niższy o około 6%. Wygląda na to, że kałuże i mokre siodełka działają dłużej niż sam deszcz. W modelu dodałam cechę: suma opadu z ostatnich 6 godzin. Dała 0,4 punktu procentowego poprawy MAPE.

## Ograniczenia

Stacja pogodowa jest jedna dla całego miasta, położona przy lotnisku, kilka kilometrów od centrum. W centrum bywa cieplej o 1 do 2 stopni z powodu zabudowy. Gdyby był dostęp do gęstszej sieci pomiarowej, cechy pogodowe byłyby precyzyjniejsze.
