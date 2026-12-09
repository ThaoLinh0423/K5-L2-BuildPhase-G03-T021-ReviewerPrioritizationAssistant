package com.reviewer.entity;
import jakarta.persistence.*;
@Entity @Table(name="users")
public class User {
 @Id @GeneratedValue(strategy=GenerationType.IDENTITY) public Long id;
 @Column(nullable=false,unique=true,length=50) public String username;
 @Column(nullable=false,length=100) public String passwordHash;
 @Column(nullable=false,length=16,columnDefinition="varchar(16) default 'USER'") public String role="USER";
}
