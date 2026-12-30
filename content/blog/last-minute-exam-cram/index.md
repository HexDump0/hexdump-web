+++
title = "Last Minute Exam Cram!"
date = 2026-12-30
draft = false
description = "Finding a redacted maths question from the working for the previous one, and figuring out where two cans of C4 were photographed. An OSINT writeup for idktheCTF 2026."
[taxonomies]
tags = ["ctf", "osint"]
+++

`Last Minute Exam Cram!` was a chall by Qu1ck5h0t at idktheCTF 2026. We get a single file `examcram.jpg`.

{% set exam_image = resize_image(path="content/blog/last-minute-exam-cram/images/exam.jpg", width=660, height=800, op="fit") %}
<img src="{{ exam_image.url }}" style="margin-inline:auto" alt="Two energy drinks, a laptop showing a redacted exam and handwritten maths on a patio table.">

We need to find the ZIP code of the coffee shop and the correct option for the question on the laptop. The flag format is `idk{zip_code_letter_answer}`.

## Question 13

{% set screen_image = resize_image(path="content/blog/last-minute-exam-cram/images/screen.jpg", width=1000, height=500, op="fit") %}
<img src="{{ screen_image.url }}" alt="The PDF viewer reads 10 of 16. Question 13 and all five options are blacked out.">

Welp almost everything is covered up, so lets try to see whats going on in the sheet of paper below

{% set notes_image = resize_image(path="content/blog/last-minute-exam-cram/images/notes.jpg", width=1150, height=550, op="fit") %}
<img src="{{ notes_image.url }}" alt="Working for question 12, with a rectangle inside a circle, a radius of 5 and a boxed E. The space after 13 is blank.">

Seems like its the solution to **question 12**

Ignoring the trapezium at the top. On the right theres a rectangle inside a circle with a line from the centre to a corner labelled 5. On the left we have `V = pi(r^2)h`, the volume of a cylinder followed by a bunch of differentiation.

So we're probably looking for a question asking for the maximum volume of a cylinder that fits inside a sphere of radius 5

Searching for `"right circular cylinder" "sphere of radius 5" "maximum possible volume" paper 1` turns up the [2016 TMUA practice paper, Paper 1](https://uat-wp.s3.eu-west-2.amazonaws.com/wp-content/uploads/2024/05/07125112/TMUA-2016-paper-1.pdf#page=9) TMUA is the Test of Mathematics for University Admission.

Here's the diagram from question 12 on page 9, along with option E.

{% set cylinder_image = resize_image(path="content/blog/last-minute-exam-cram/images/cylinder.png", width=480, height=480, op="fit") %}
{% set choice_image = resize_image(path="content/blog/last-minute-exam-cram/images/choice.png", width=300, height=120, op="fit") %}
<div style="display:flex;align-items:center;justify-content:space-evenly;background:white;max-width:520px;margin-inline:auto">
<img style="width:52%;margin:0" src="{{ cylinder_image.url }}" alt="TMUA 2016 Paper 1, question 12. The four corners of the rectangle touch the circle.">
<img style="width:36%;margin:0" src="{{ choice_image.url }}" alt="Option E is 500 times the square root of 3 times pi, divided by 9.">
</div>

The diagram matches and option E is exactly whats written on the last line, `500√3π/9`. Now lets get to question 13

{% set question_image = resize_image(path="content/blog/last-minute-exam-cram/images/question.png", width=1000, height=550, op="fit") %}
<img src="{{ question_image.url }}" alt="Question 13 asks how many real roots the polynomial has. Options A through E correspond to 1 through 5.">

Luckily for us the [worked answers](https://uat-wp.s3.eu-west-2.amazonaws.com/wp-content/uploads/2024/05/07125113/TMUA-2016-paper-1-worked-answers.pdf#page=16) are online too. Scroll down to the bottom of page 16 and we get both parts of the answer.

{% set answer_image = resize_image(path="content/blog/last-minute-exam-cram/images/answer.png", width=1100, height=200, op="fit") %}
<img src="{{ answer_image.url }}" alt="The worked solution for question 13 confirms three real roots, option C.">

So far we've got `idk{?????_C_3}`.

## Where was this taken?

{% set wood_image = resize_image(path="content/blog/last-minute-exam-cram/images/wood.jpg", width=450, height=720, op="fit") %}
{% set mural_image = resize_image(path="content/blog/last-minute-exam-cram/images/mural.png", width=1050, height=500, op="fit") %}
<div style="display:flex;gap:2%;align-items:center">
<img src="{{ wood_image.url }}" style="width:23%;margin:0" alt="Behind the red can, parts of BETTER TO DRINK, LESS THAN 3% OF and GOOD ENOUGH are visible.">
<img src="{{ mural_image.url }}" style="width:75%;margin:0" alt="A separate example of the Coffea Arabica mural. The sentence ends with GOOD ENOUGH FOR STARBUCKS.">
</div>

Look at the wall behind the red can. We can read `LESS THAN 3% OF` and just below it `OOD ENOUGH` we would make a guess that it was supposed to be `GOOD ENOUGH`

On searching for `"less than 3%" "good enough" coffee`.

One of the results is [this PDF](https://www.anacafe.org/uploads/file/0b738767c4eb45329398d5d5a165bc75/Presentacion-Esther-Eskenasy.pdf#page=14). On slide 14 theres a photo of another cafe with the same text on the wall

{% set slogan_image = resize_image(path="content/blog/last-minute-exam-cram/images/slogan.png", width=900, height=300, op="fit") %}
<img src="{{ slogan_image.url }}" style="width:100%;max-width:640px;margin-inline:auto" alt="The mural reads BETTER TO DRINK, followed by LESS THAN 3% OF THE WORLD’S COFFEE IS GOOD ENOUGH FOR STARBUCKS.">

This time we can read what comes after `GOOD ENOUGH`. **FOR STARBUCKS**.


## Which Starbucks?


To narrow it down we went back to the chall. The authors public profile gives us a lead around Glover Park in Washington, DC. Searching for `Starbucks near Glover Park DC` brought up [one at 1810 Wisconsin Ave NW](https://www.reqly.ai/places/starbucks-washington-dc-37dd1cc3-c70b-44aa-93c5-c254e37d80ba)

The listing gives us a ZIP code `20007` and mentions outdoor seating. Could we find out a bit more about the patio?

Looking up the address turned up a liquor licence application from 2015

{% set notice_image = resize_image(path="content/blog/last-minute-exam-cram/images/notice.png", width=900, height=300, op="fit") %}
<img src="{{ notice_image.url }}" style="max-width:min(100%,630px);margin-inline:auto" alt="DC licence application ABRA-100546 lists Starbucks Coffee number 722 at 1810 Wisconsin Avenue NW.">

On [page 9 of the hearing notices](https://abra.dc.gov/sites/default/files/dc/sites/abra/publication/attachments/ProtestNotices1092015.pdf#page=9), the application mentions 33 seats in a “summer garden”. To see what they meant by that, we can search for the licence number in the screenshot, `ABRA-100546`.

That led to a [local meeting agenda](https://georgetownmetropolitan.com/2015/11/02/anc-meeting-tonight/). It lists the same address and describes the “summer garden” as a **33 seat outdoor roof deck**.

Now we have a Starbucks with outdoor seating in the right area, and sure enough trying the ZIP code for the starbucks(`20007`) Gives us the flag

```text
idk{20007_C_3}
```
