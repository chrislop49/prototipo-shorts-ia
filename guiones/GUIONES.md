# Guiones del robot de Shorts (v18)

Historias originales estilo pueblo loco, SIN «todos dicen una frase»
(Christian pidió salir de ese formato el 23 dic 2026; las de frase
única quedaron archivadas en `guiones/archivo-frase-unica/`).

Cada guion: protagonista nuevo que no entiende la regla, ejemplos
en cadena por escenarios (escuela, autobús, mercado, calle de
colores, cocina), giro emotivo, final que resuelve y remate cómico.
El campo `set` elige escenario, `motif` el sonido de la regla,
`fx` el efecto visual (moneda, huellas, puerta, seca...) y `sfx`
la onomatopeya que se ve y se oye como efecto, nunca como voz.

## En este pueblo cada persona tenía su propia canción

`guiones/01-cancion-personal.json` · 24 escenas · sets: autobus, bus_interior, calle_colores, cocina, escuela, mercado, plaza, salon

1. **Narrador:** En este pueblo, cada persona tenía una canción que sonaba cuando llegaba. [calle_colores · cancion]
2. **Nico:** Acabo de mudarme... ¿por qué suena música cuando entra la gente? [calle_colores]
3. **Luna:** Porque la campana vieja nos aprendió el corazón, Nico. [calle_colores · cancion]
4. **Narrador:** En la escuela, la maestra llegaba con tambores y trompetas. [escuela · campana]
5. **La maestra:** ¡Buenos días! Mi canción siempre llega antes que yo. [salon · cancion]
6. **Tomás:** La mía es rapidísima, como de carrera de bicicletas. [salon · cancion]
7. **Narrador:** El autobús anunciaba a don Jorge con bocina y maracas. [autobus · bocina]
8. **Don Jorge el chofer:** ¡Súbanse! Mi canción no espera ni en la parada. [bus_interior · cancion]
9. **Narrador:** En el mercado, doña Rosa sonaba a fiesta con banderines. [mercado · cancion]
10. **Doña Rosa:** La tuya todavía no suena, mijo. Qué raro. [mercado]
11. **Nico:** Entré a la escuela, al autobús, al mercado... y nada. [mercado]
12. **El alcalde:** ¡Atención! Mañana es el festival de las canciones del pueblo. [plaza · cancion]
13. **Nico:** ¿Y si mi canción nunca aparece, alcalde? [plaza]
14. **La abuela:** Ven a desayunar, Nico. Mañana es el festival y con pan se escucha mejor. [cocina · puerta]
15. **La abuela:** Tu abuelo tampoco sonaba al principio, ¿sabías? [cocina]
16. **Nico:** ¿Y cuándo empezó a sonar su canción, abuela? [cocina]
17. **La abuela:** Cuando ayudó a alguien sin que nadie se lo pidiera. [cocina · brillo]
18. **Narrador:** Esa tarde, el viento tiró los banderines del festival. [mercado · golpe · ¡FIU!]
19. **Sofía:** ¡Se vuela el letrero del festival, Nico! [mercado]
20. **Nico:** ¡Yo lo agarro! ¡Toby, ayúdame con la cuerda! [mercado · ladrido · ¡ZAS!]
21. **Narrador:** Y justo cuando lo salvó... sonó una canción nueva. [mercado · cancion]
22. **Luna:** ¡Es la tuya, Nico! ¡Suena a aventura y a casa! [calle_colores · cancion]
23. **El alcalde:** La mía suena a discurso... pero con tambores, eso sí. [plaza · cancion]
24. **Narrador:** ¿Cómo sonaría tu canción cuando llegas a un lugar? [calle_colores · cancion]

## En este pueblo las huellas brillaban según tu emoción

`guiones/02-huellas-que-brillan.json` · 25 escenas · sets: autobus, bosque, bus_interior, calle_colores, cocina, escuela, mercado, plaza, salon

1. **Narrador:** En este pueblo, tus huellas brillaban según lo que sentías. [calle_colores · brillo · fx:huellas]
2. **Nico:** ¿Por qué el piso se llena de lucecitas cuando camino? [calle_colores · fx:huellas]
3. **Luna:** Amarillo es alegría. Azul es tristeza. Rojo, enojo. [calle_colores · brillo · fx:huellas]
4. **Narrador:** En la escuela, nadie podía esconder un mal día. [escuela · campana · fx:huellas]
5. **La maestra:** Tomás, tus huellas están azules. ¿Qué te pasó? [salon · fx:huellas]
6. **Tomás:** Perdí mi pelota favorita en el mercado. [salon · fx:huellas]
7. **Narrador:** En el autobús, las huellas del chofer brillaban verdes: calma. [autobus · bocina · fx:huellas]
8. **Don Jorge el chofer:** Veinte años manejando y mis huellas nunca se enojan. [bus_interior · fx:huellas]
9. **Luis:** Mis huellas rojas no son enojo... ¡es que no desayuné! [mercado · brillo · fx:huellas]
10. **Narrador:** Pero una mañana aparecieron huellas moradas en la calle. [calle_colores · brillo · fx:huellas]
11. **Don Pedro:** Morado es miedo, mijo. Alguien camina asustado de noche. [calle_colores · fx:huellas]
12. **Nico:** Las huellas van del mercado... hasta la casa de la abuela. [mercado · fx:huellas]
13. **Luna:** ¿Y si es algo grande que viene por el pan? [mercado · fx:huellas]
14. **Luna:** Se desvían al parque y se juntan... caminaba despacito, con miedo. [mercado · brillo · fx:huellas]
15. **Narrador:** Con la linterna y Toby, siguieron el rastro hasta el parque oscuro. [bosque · ladrido · fx:huellas]
16. **Toby el perro:** ¡Guau guau! [bosque · ladrido · fx:huellas]
17. **Nico:** No es un monstruo... es el nene, se perdió buscando su casa. [bosque · brillo · fx:huellas]
18. **El nene:** ¡Casa! ¡Casa! [bosque · fx:huellas]
19. **La abuela:** ¡Mi nene! Toby me trajo corriendo. Salió por la cocina sin avisar. [cocina · puerta · fx:huellas]
20. **Narrador:** Al abrazarlo, sus huellas se volvieron doradas de alivio. [cocina · brillo · fx:huellas]
21. **El alcalde:** Desde hoy, farolas nuevas en cada esquina del pueblo. [plaza · fx:huellas]
22. **Narrador:** De regreso, Toby siguió unas huellas amarillas hasta el puesto de fruta. [mercado · ladrido · fx:huellas]
23. **Tomás:** ¡Y apareció mi pelota! Estaba bajo el puesto de fruta. [mercado · brillo · fx:huellas · ¡ZAS!]
24. **Luis:** Ya desayuné y mis huellas son amarillas. ¡Era hambre! [mercado · fx:huellas]
25. **Narrador:** ¿De qué color brillarían tus huellas hoy? [calle_colores · brillo · fx:huellas]

## En este pueblo las puertas llevaban a ayer

`guiones/03-puertas-a-ayer.json` · 22 escenas · sets: autobus, bus_interior, calle_colores, cocina, escuela, mercado, plaza, salon

1. **Narrador:** En este pueblo, algunas puertas no llevaban a otra calle. Llevaban a ayer. [calle_colores · puerta · fx:puerta]
2. **Nico:** Entré a la tienda... y salí en el festival de ayer. [mercado · puerta · fx:puerta]
3. **Luis:** La puerta azul es de ayer, la verde de hoy. Y mi pan, de hoy. [mercado · fx:puerta]
4. **Narrador:** En la escuela, la puerta del salón repetía la clase de ayer. [escuela · campana]
5. **La maestra:** Nadie entra dos veces al examen de ayer, ¿entendido? [salon]
6. **Tomás:** Yo solo quería ver si aprobaba... otra vez. [salon]
7. **Narrador:** El autobús tenía una puerta que llegaba antes de salir. [autobus · bocina]
8. **Don Jorge el chofer:** Por esa puerta llegas temprano. Por esta, normalito. [bus_interior · puerta]
9. **La abuela:** Las puertas se desordenaron el día que el reloj se durmió. [cocina · reloj]
10. **Nico:** Abuela, ayer perdí la foto de mi abuelo en el mercado. [cocina]
11. **La abuela:** Entonces hoy es buen día para visitar ayer, mijo. [cocina · puerta]
12. **Narrador:** Nico y Luna cruzaron la puerta azul del mercado, con el corazón rápido. [mercado · puerta · fx:puerta · ¡TOC!]
13. **Luna:** ¡Ahí está tu foto! Bajo el puesto de las flores. [mercado · brillo]
14. **Nico:** ¡La tengo! Pero... ¿cómo volvemos a hoy? [mercado · fx:puerta]
15. **Don Pedro:** La puerta verde, mijo. Al cruzarla, el reloj despierta. [calle_colores · puerta · fx:puerta]
16. **Narrador:** Al cruzar, el reloj de la plaza despertó de golpe. [plaza · reloj · fx:puerta · ¡ZAS!]
17. **El alcalde:** ¡Las puertas vuelven a su calle! ¡Que suene la campana! [plaza · campana · fx:puerta]
18. **Nico:** Abuela, mira. La foto volvió conmigo a hoy. [cocina · brillo]
19. **La abuela:** Tu abuelo siempre encontraba el camino de regreso. [cocina]
20. **Don Jorge el chofer:** Mi puerta de temprano ya no funciona. Llegaré normal, ni modo. [autobus · bocina]
21. **Luis:** Y yo ya no vendo el pan de ayer como pan de hoy. [mercado]
22. **Narrador:** ¿Qué puerta abrirías tú: la de ayer o la de hoy? [calle_colores · puerta]

## En este pueblo la gravedad se apagaba los jueves

`guiones/04-gravedad-jueves.json` · 22 escenas · sets: autobus, bus_interior, calle_colores, cocina, escuela, mercado, plaza, salon

1. **Narrador:** En este pueblo, la gravedad se apagaba todos los jueves. [calle_colores · brillo]
2. **Nico:** ¿Por qué todos flotan como globos en la calle? [calle_colores]
3. **Luna:** Porque la luna se acerca a saludar y nos jala tantito. [calle_colores]
4. **Narrador:** En la escuela, los jueves la clase era en el techo. [salon · campana]
5. **La maestra:** Pupitres amarrados, niños amarrados. Como cada jueves. [salon]
6. **Tomás:** ¡Yo escribo flotando y me sale la letra bonita! [escuela]
7. **Narrador:** El autobús de los jueves no rodaba: navegaba por el aire. [autobus · bocina]
8. **Don Jorge el chofer:** Cinturones puestos. Hoy la ruta pasa sobre el mercado. [bus_interior]
9. **Luis:** ¡Los jueves el pan vuela solo hasta tu casa! [mercado · brillo]
10. **Doña Rosa:** Y la fruta se acomoda sola en el puesto, mijo. [mercado]
11. **La abuela:** En mi cocina, la sopa flota y se sirve sola. [cocina]
12. **Narrador:** Pero un jueves, el nene flotó demasiado alto. [calle_colores · golpe]
13. **El nene:** ¡Alto! ¡Alto! [calle_colores]
14. **Doña Rosa:** ¡Mi nene! ¡Alguien que lo agarre, por favor! [calle_colores]
15. **Mateo:** ¡Yo salto! ¡Casi lo alcanzo... casi! [calle_colores]
16. **Narrador:** Mateo saltó tan alto que también se quedó flotando. [calle_colores · brillo]
17. **Toby el perro:** ¡Guau guau! [calle_colores · ladrido]
18. **Narrador:** Toby voló, los amarró con su capa y bajó despacito. [plaza · brillo]
19. **Doña Rosa:** ¡Gracias, Toby! ¡Y gracias, Mateo, por intentarlo! [plaza]
20. **El alcalde:** Desde hoy, los jueves todos usan cuerda de seguridad. [plaza · campana]
21. **Luis:** Y el pan seguirá volando. Eso no se negocia. [mercado]
22. **Narrador:** ¿Qué harías tú si la gravedad se apagara un día? [calle_colores · brillo]

## En este pueblo solo los perros tenían poderes

`guiones/05-perros-con-poderes.json` · 25 escenas · sets: autobus, bosque, bus_interior, calle_colores, cocina, escuela, mercado, plaza, salon

1. **Narrador:** En este pueblo nadie tenía poderes... excepto los perros. [calle_colores · ladrido]
2. **Luna:** ¡Toby vuela! ¡Los perros aquí son los héroes! [calle_colores · brillo · ¡FIU!]
3. **La abuela:** Porque una estrella fugaz cayó en el parque de los perros. [bosque · brillo]
4. **Nico:** ¿Y los humanos? ¿Nosotros no podemos hacer nada? [calle_colores]
5. **Doña Rosa:** Nada, mijo. Ni abrir un frasco sin pedir ayuda. [mercado]
6. **Narrador:** En la escuela, Toby bajaba los libros del estante alto. [escuela · campana]
7. **La maestra:** Gracias, Toby. Tú sí llegas a la repisa de arriba. [salon]
8. **Narrador:** El autobús se quedó sin batería y Toby lo empujó volando. [autobus · bocina]
9. **Don Jorge el chofer:** ¡Este perro maneja mejor que yo, y sin volante! [bus_interior · ladrido]
10. **Luis:** ¡Y a mí me bajó la caja más alta del mercado! [mercado]
11. **Tomás:** ¡Y rescató mi pelota del tejado más alto! [calle_colores]
12. **Narrador:** Los humanos intentaron tener poderes. Salió mal. [plaza]
13. **Nico:** ¡Yo también puedo volar! ¡Miren todos! [plaza · golpe · ¡PAF!]
14. **Luna:** Nico... mejor deja los poderes a Toby. [plaza]
15. **Narrador:** Una tarde, la tormenta tiró el letrero gigante del mercado. [mercado · golpe · ¡BOOM!]
16. **Sofía:** ¡El letrero va a caer sobre Tomás! [mercado]
17. **Toby el perro:** ¡Guau guau guau! [mercado · ladrido]
18. **Narrador:** Toby voló, lo agarró con su capa... ¡y lo bajó suavecito! [mercado · brillo]
19. **Tomás:** ¡Me salvó Toby! ¡Es el mejor héroe del pueblo! [mercado]
20. **Narrador:** Pero esa noche, tras ayudar a todos sin un gracias, Toby se quedó sin brillo. [cocina]
21. **Luna:** Sus poderes se acaban si nadie le da las gracias. [cocina]
22. **Mateo:** Entonces mañana todo el pueblo le dice gracias, juntos. [cocina]
23. **El alcalde:** ¡Gracias, Toby! Y yo arreglo el letrero caído del mercado. [plaza · campana]
24. **Narrador:** Y Toby volvió a brillar sobre las casas de colores. [calle_colores · brillo]
25. **Narrador:** ¿Tu perro también es un héroe secreto? [calle_colores · ladrido]

## ¿Y si tu abuela llevara 10 años dejándote pistas en secreto?

`guiones/06-abuela-pistas-secretas.json` · 22 escenas · sets: autobus, bus_interior, calle_colores, cocina, escuela, interior, mercado, salon

1. **Narrador:** ¿Y si tu abuela llevara diez años dejándote pistas en secreto? [calle_colores · brillo]
2. **Narrador:** Todo empieza un martes. Se te cae el lápiz en la escuela. [salon · campana · ¡PLOP!]
3. **Narrador:** Lo recoges... y debajo de tu pupitre hay una nota con tu nombre. [salon · brillo]
4. **Nico:** «Hoy ayuda a alguien sin que te lo pida». ¿Quién escribió esto? [escuela · puerta]
5. **Narrador:** En el recreo, a Tomás se le caen todos sus libros. ¡PAF! [escuela · golpe · ¡PAF!]
6. **Narrador:** Tú los recoges. Y dentro de uno... hay otra nota igualita. [escuela · brillo]
7. **Tomás:** ¡Gracias! Oye, ¿por qué sonríes como si supieras un secreto? [escuela]
8. **Narrador:** En la cocina, tu abuela te sirve sopa y finge que no sabe nada. [cocina · puerta]
9. **La abuela:** Come, mijo. Mañana es un día importante, ¿verdad? [cocina]
10. **Narrador:** ¿Importante por qué? Nadie te dijo nada de mañana. [cocina · reloj]
11. **Narrador:** En el mercado, doña Rosa te guiña un ojo. Luis también. [mercado · campana]
12. **Doña Rosa:** Tu abuela siempre deja las mejores pistas, mijo. [mercado]
13. **Narrador:** En el autobús, don Jorge te entrega un sobre sin decir palabra. [autobus · bocina]
14. **Don Jorge el chofer:** Yo solo manejo. Las pistas no son asunto mío. [bus_interior]
15. **Narrador:** El sobre dice: «Busca donde duerme la libreta azul». [calle_colores · brillo]
16. **Narrador:** Corres a casa. La libreta azul está bajo la almohada de tu abuela. [interior · puerta · ¡BOOM!]
17. **Narrador:** La abres temblando... y se te cae el corazón al piso. [interior · brillo]
18. **La abuela:** Diez años anotando cada vez que fuiste bueno, mijo. [cocina]
19. **Nico:** ¿Todo esto era una prueba, abuela? ¿Desde que nací? [cocina]
20. **La abuela:** Era mi manera de cuidarte... y de prepararte. [cocina · brillo]
21. **Narrador:** Pero la última página tiene una fecha: mañana. Y una sola línea. [interior · reloj]
22. **Narrador:** ¿Qué crees que pase mañana? Cuéntame en los comentarios. [calle_colores · brillo]

## Soy la fuente de la plaza y guardo los deseos del pueblo

`guiones/07-fuente-de-la-plaza.json` · 25 escenas · sets: plaza_fuente

1. **La fuente de la plaza:** Soy la fuente de la plaza. Guardo los deseos del pueblo. [plaza_fuente · agua]
2. **La fuente de la plaza:** La regla es simple: moneda al agua, deseo en secreto. [plaza_fuente · moneda]
3. **La fuente de la plaza:** Si alguien más lo escucha, el deseo se duerme. [plaza_fuente · agua]
4. **Don Beto el panadero:** En secreto: que llueva tantito sobre mi trigo. [plaza_fuente · moneda · fx:moneda]
5. **La fuente de la plaza:** Nadie lo escuchó. Esa tarde llovió sobre su trigo. [plaza_fuente · lluvia · fx:lluvia]
6. **La abuela:** En secreto: que mis flores amanezcan abiertas. [plaza_fuente · moneda · fx:moneda]
7. **La fuente de la plaza:** Nadie lo escuchó. Amanecieron abiertas, todas. [plaza_fuente · brillo]
8. **El alcalde:** ¡Escuchen todos! ¡Que el reloj nunca se atrase! [plaza_fuente · moneda · fx:moneda]
9. **La fuente de la plaza:** Todos lo escucharon: su deseo se durmió y pierdo agua. [plaza_fuente · reloj]
10. **La fuente de la plaza:** Como se durmió, el reloj se quedó en casi las cinco. [plaza_fuente · reloj]
11. **La fuente de la plaza:** Tomás venía a las cinco, Luna después; llegaron juntos. [plaza_fuente · reloj]
12. **Tomás:** En secreto: quiero caminar junto a ella. [plaza_fuente · moneda · fx:moneda]
13. **Luna:** En secreto: quiero caminar junto a él. [plaza_fuente · moneda · fx:moneda]
14. **La fuente de la plaza:** Sus monedas cayeron juntas, en mi corazón. [plaza_fuente · brillo · fx:corazon · ¡PLOP!]
15. **La fuente de la plaza:** Un deseo roto me quita fuerza, y me quedé seca. [plaza_fuente · agua · fx:seca]
16. **La abuela:** ¡Está seca! ¡Avisen a todo el pueblo! [plaza_fuente · golpe · fx:seca]
17. **La maestra:** ¡Sin agua no hay deseos! ¡A la plaza! [plaza_fuente · campana · fx:seca]
18. **La fuente de la plaza:** Frente a frente, por fin. [plaza_fuente · brillo · fx:seca]
19. **Tomás:** Luna, mi deseo eras tú: caminar contigo. [plaza_fuente · brillo · fx:corazon]
20. **Luna:** ¡El mío también! Ya no es secreto. [plaza_fuente · brillo · fx:corazon]
21. **La fuente de la plaza:** Ya no necesitaba esconderse... y desperté. [plaza_fuente · agua · fx:corazon]
22. **La fuente de la plaza:** Llovió sobre el trigo; compartieron un paraguas chiquito. [plaza_fuente · lluvia · fx:paraguas]
23. **La fuente de la plaza:** Salió el arcoíris; las flores se abrieron. [plaza_fuente · brillo · fx:arcoiris]
24. **El alcalde:** ¡El reloj anda otra vez! La próxima, en secreto. [plaza_fuente · reloj]
25. **La fuente de la plaza:** Ahora caminan juntos a las cinco. ¿Qué deseo me contarías? [plaza_fuente · agua · fx:corazon]

## En este pueblo las sombras llegan cinco minutos tarde

`guiones/08-sombras-tarde.json` · 25 escenas · sets: calle, calle_colores, cocina, escuela, mercado, plaza, salon

1. **Narrador:** En este pueblo, las sombras llegan cinco minutos tarde. [calle_colores · brillo]
2. **Narrador:** Tu sombra no muestra dónde estás. Muestra dónde estabas. [calle]
3. **Luna:** ¡Miren! Mi sombra sigue desayunando en la cocina. [cocina · campana]
4. **Mateo:** Y la mía todavía viene corriendo desde la escuela. [escuela]
5. **La abuela:** Por eso aquí nadie corre: las sombras se marean. [mercado]
6. **Don Beto el panadero:** ¡Mi ventana! ¡Alguien rompió el vidrio de la panadería! [mercado · golpe · ¡CRASH!]
7. **Don Beto el panadero:** Y el único cerca era Nico, con su pelota. [mercado]
8. **Nico:** Yo no fui. Mi pelota ni siquiera es de vidrio. [mercado]
9. **El alcalde:** Pues alguien tiene que pagar ese vidrio. [plaza]
10. **Luna:** Esperen. Todavía no llega la sombra de Nico. [plaza · reloj]
11. **Mateo:** Cinco minutos. Su sombra dirá dónde estaba. [plaza · reloj]
12. **Narrador:** Todo el pueblo se quedó mirando el suelo. [plaza]
13. **Narrador:** Y la sombra de Nico llegó... sentada en un pupitre. [escuela · brillo]
14. **La maestra:** Nico estaba en mi clase, copiando la tarea. [salon]
15. **Nico:** ¿Ven? Yo no rompí nada. [plaza]
16. **Don Beto el panadero:** Entonces, ¿quién rompió mi ventana? [mercado]
17. **Luna:** Miren esa otra sombra. Viene saltando. [mercado]
18. **Narrador:** Era la sombra de Toby, persiguiendo al gato del mercado. [mercado · ladrido]
19. **Toby el perro:** ¡Guau guau! [mercado · ladrido]
20. **Mateo:** Toby saltó, tumbó la maceta y la maceta rompió el vidrio. [mercado · golpe · ¡PAM!]
21. **Don Beto el panadero:** Perdón, Nico. Acusé antes de que llegara tu sombra. [mercado]
22. **El alcalde:** Nueva regla: en este pueblo se espera a las sombras. [plaza · campana]
23. **Luna:** Y Toby ahora persigue gatos lejos de las ventanas. [calle_colores]
24. **Narrador:** Desde entonces, nadie acusa a nadie sin su sombra. [calle_colores · brillo]
25. **Narrador:** ¿Tu sombra qué contaría de ti? Cuéntame en los comentarios. [calle_colores]

## En este pueblo los espejos guardan el reflejo de ayer

`guiones/09-espejos-de-ayer.json` · 25 escenas · sets: calle_colores, cocina, interior

1. **Narrador:** En este pueblo, los espejos guardan el reflejo de ayer. [calle_colores · brillo]
2. **Narrador:** Te miras hoy, y te saluda el tú de ayer. [interior]
3. **Luna:** Ayer traía el pelo horrible. Hoy el espejo me lo recuerda. [interior]
4. **Mateo:** Yo tengo un problema peor: escondí el regalo de mamá. [cocina]
5. **Mateo:** Lo escondí tan bien que ni yo sé dónde está. [cocina]
6. **Luna:** ¿Cuándo lo escondiste? [cocina]
7. **Mateo:** Ayer, como a esta hora. Antes de la comida. [cocina · reloj]
8. **Luna:** Entonces el espejo de ayer lo vio todo. [interior · brillo]
9. **Narrador:** Corrieron al espejo grande del pasillo. [interior]
10. **Narrador:** Y ahí estaba el Mateo de ayer, de puntitas. [interior]
11. **Mateo:** ¡Lo metí en la caja de los zapatos viejos! [interior · brillo]
12. **Luna:** Espera. Mira quién más sale en el espejo. [interior]
13. **Narrador:** Ayer, a esa hora, la abuela estaba sola en la cocina. [cocina]
14. **La abuela:** Hoy nadie vino a probar mi sopa. [cocina]
15. **Mateo:** Ayer comimos en la calle y no la invitamos. [cocina]
16. **Luna:** El espejo no solo guardó tu regalo, Mateo. [interior]
17. **Mateo:** Guardó lo que no vimos. [interior]
18. **Narrador:** Mateo sacó el regalo de la caja de zapatos. [interior · brillo]
19. **Mateo:** Pero primero, abuela: hoy tu sopa es el plato principal. [cocina · campana]
20. **La abuela:** ¿Y eso? ¿Vinieron todos? [cocina]
21. **Doña Rosa:** Y traje el postre, como antes. [cocina]
22. **Narrador:** Esa tarde la cocina se llenó como en los viejos tiempos. [cocina · cancion]
23. **La abuela:** Mañana el espejo mostrará una cocina llena. [cocina]
24. **Mateo:** Que así se vea siempre el ayer. [calle_colores · brillo]
25. **Narrador:** ¿Qué te mostraría tu espejo de ayer? Cuéntame en los comentarios. [calle_colores]

## En este pueblo los árboles caminan de noche buscando agua

`guiones/10-arboles-que-caminan.json` · 25 escenas · sets: bosque, calle, calle_colores, escuela, plaza, plaza_fuente

1. **Narrador:** En este pueblo, los árboles caminan de noche. [bosque · brillo]
2. **Narrador:** Solo cuando tienen sed. Y este verano, mucha. [calle]
3. **Luna:** El árbol de la plaza amaneció junto a la escuela. [escuela]
4. **Mateo:** Y dejó un caminito de hojas hasta la esquina. [calle]
5. **El alcalde:** ¡Los árboles se están yendo del pueblo! [plaza]
6. **La abuela:** No se van, alcalde. Están buscando agua. [plaza · agua]
7. **Don Beto el panadero:** La fuente de la plaza lleva días casi seca. [plaza_fuente · agua]
8. **Luna:** Si los árboles buscan agua, ellos saben dónde hay. [plaza]
9. **Mateo:** Esta noche los seguimos. Sin hacer ruido. [calle]
10. **Narrador:** A medianoche, las raíces empezaron a crujir. [bosque · golpe · ¡CRACK!]
11. **Luna:** ¡Está caminando! ¡El árbol grande está caminando! [bosque]
12. **Narrador:** Paso a paso, los árboles bajaron hacia el barranco. [bosque]
13. **Mateo:** Se detuvieron junto a esas piedras enormes. [bosque]
14. **Luna:** Escucha. Debajo de las piedras suena agua. [bosque · agua]
15. **Narrador:** Era el manantial viejo, tapado por un derrumbe. [bosque · agua]
16. **Mateo:** Por eso la fuente se secó: el agua quedó atrapada. [plaza_fuente · agua]
17. **El alcalde:** ¡Todos a mover piedras! ¡El pueblo entero! [bosque · campana]
18. **Narrador:** Piedra por piedra, el manantial volvió a respirar. [bosque · agua]
19. **Luna:** ¡Agua! ¡Está saliendo el agua! [bosque · agua · ¡SPLASH!]
20. **Narrador:** El arroyo bajó cantando hasta la plaza. [calle_colores · agua]
21. **Don Beto el panadero:** ¡La fuente volvió a llenarse! [plaza_fuente · agua]
22. **La abuela:** Los árboles nos llevaron al agua. Como siempre. [plaza]
23. **Narrador:** Esa noche, cada árbol regresó a su sitio a beber. [bosque · brillo]
24. **Mateo:** Y si un árbol amanece en otro lado, ya sabemos por qué. [calle_colores]
25. **Narrador:** ¿Los árboles de tu pueblo a dónde caminarían? Cuéntame en los comentarios. [calle_colores]
